"""
ChapterManager — 章節上傳、狀態機、增量處理
LLMNERExtractor — 基於 LLM 的命名實體識別
"""

import asyncio
import json
import traceback
import threading
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

from openai import OpenAI
from sqlalchemy.orm import Session

from ..config import Config
from ..models.database import ChapterDB, SessionLocal
from ..models.task import TaskManager, TaskStatus
from ..services.novel_graph import NovelGraph
from ..utils.llm_utils import async_call_llm
from ..utils.logger import get_logger

logger = get_logger('storyforge.chapter_manager')

# ────────── 章節狀態機 ──────────

VALID_TRANSITIONS = {
    "uploaded": ["extracting", "failed"],
    "extracting": ["ner_done", "failed"],
    "ner_done": ["graph_updated", "failed"],
    "graph_updated": [],
    "failed": ["uploaded"],  # retry
}


def _transition_status(current: str, target: str) -> bool:
    return target in VALID_TRANSITIONS.get(current, [])


# ────────── LLM NER 提取器 ──────────

class LLMNERExtractor:
    """基於 LLM 的中文小説 NER 提取器"""

    SYSTEM_PROMPT = """你是中文小説知識圖譜專家。從文本中提取實體和關係。

規則：
1. 角色用全名，不要拆成姓/名
2. 時空層級要標注層級深度
3. 能力要標注擁有者
4. 規則要標注作用域
5. 如果提到已知實體的新信息，也要列出（用於更新）
6. 只提取文本中明確出現的實體和關係，不要推測

輸出 JSON 格式：
{
  "new_entities": [{"name": "...", "type": "...", "description": "...", "attributes": {...}}],
  "updated_entities": [{"name": "...", "new_info": "..."}],
  "new_relationships": [{"source": "...", "target": "...", "type": "...", "description": "..."}]
}"""

    @staticmethod
    def extract(
        text: str,
        ontology: Dict,
        existing_entities: Optional[List[Dict]] = None,
        chapter_num: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        調用 LLM 執行 NER 提取。

        Args:
            text: 章節文本
            ontology: 本體定義 {"entity_types": [...], "edge_types": [...]}
            existing_entities: 已有實體列表（幫助 LLM 做增量更新）
            chapter_num: 章節號

        Returns:
            NER 結果 dict
        """
        user_prompt = LLMNERExtractor._build_user_prompt(
            text, ontology, existing_entities, chapter_num,
        )

        # 使用異步 LLM 調用，通過 asyncio.run 在同步上下文中執行
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        async def _do_extract():
            return await async_call_llm(
                system_prompt=LLMNERExtractor.SYSTEM_PROMPT,
                user_prompt=user_prompt,
                temperature=0.3,
                max_tokens=4096,
                expect_json=True,
            )

        if loop and loop.is_running():
            # 已在異步上下文中（如 Flask + asyncio），用線程繞過
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                result = pool.submit(asyncio.run, _do_extract()).result()
        else:
            result = asyncio.run(_do_extract())

        if not isinstance(result, dict) or not isinstance(result.get("new_entities"), list):
            raise ValueError("章節實體提取結果不完整")
        # 驗證並過濾結果
        return LLMNERExtractor._validate_ner_result(result, ontology)

    @staticmethod
    def _build_user_prompt(
        text: str, ontology: Dict,
        existing_entities: Optional[List[Dict]], chapter_num: Optional[int],
    ) -> str:
        parts = []

        # 本體類型
        entity_types = ontology.get("entity_types", [])
        edge_types = ontology.get("edge_types", [])
        if entity_types:
            type_names = [t.get("name", "") if isinstance(t, dict) else str(t)
                          for t in entity_types]
            parts.append(f"實體類型：{', '.join(type_names)}")
        if edge_types:
            edge_names = [t.get("name", "") if isinstance(t, dict) else str(t)
                          for t in edge_types]
            parts.append(f"關係類型：{', '.join(edge_names)}")

        # 已有實體
        if existing_entities:
            entity_summaries = []
            for e in existing_entities[:50]:  # 限制數量避免 prompt 過長
                name = e.get("name", "")
                etype = e.get("type", "")
                entity_summaries.append(f"- {name} ({etype})")
            parts.append(f"已有實體（如提到這些實體的新信息，放在 updated_entities 中）：\n" +
                         "\n".join(entity_summaries))

        if chapter_num is not None:
            parts.append(f"正在處理第 {chapter_num} 章")

        parts.append(f"\n文本內容：\n{text[:8000]}")  # 截斷避免超長

        return "\n\n".join(parts)

    @staticmethod
    def _validate_ner_result(result: Dict, ontology: Dict) -> Dict:
        """過濾不在本體中的實體類型"""
        if not result:
            return {"new_entities": [], "updated_entities": [], "new_relationships": []}

        # 構建合法類型集合
        valid_types = set()
        for t in ontology.get("entity_types", []):
            name = t.get("name", "") if isinstance(t, dict) else str(t)
            valid_types.add(name.lower())

        # 如果沒有定義類型限制，全部放行
        if not valid_types:
            return result

        # 過濾 new_entities
        filtered_entities = []
        for ent in result.get("new_entities", []):
            etype = ent.get("type", "")
            if etype.lower() in valid_types or not valid_types:
                filtered_entities.append(ent)
            else:
                logger.debug(f"NER 過濾掉未知類型: {ent.get('name')} ({etype})")

        result["new_entities"] = filtered_entities
        return result


# ────────── 章節管理器 ──────────

class ChapterManager:
    """章節上傳、狀態機、增量處理"""

    @staticmethod
    def upload_chapter(
        db: Session, project_id: str, chapter_num: int, raw_text: str,
    ) -> ChapterDB:
        """上傳新章節"""
        chapter = ChapterDB(
            id=f"ch_{uuid.uuid4().hex[:12]}",
            project_id=project_id,
            chapter_num=chapter_num,
            raw_text=raw_text,
            status="uploaded",
        )
        db.add(chapter)
        db.flush()
        return chapter

    @staticmethod
    def get_chapter(db: Session, project_id: str, chapter_num: int) -> Optional[ChapterDB]:
        return db.query(ChapterDB).filter_by(
            project_id=project_id, chapter_num=chapter_num,
        ).first()

    @staticmethod
    def list_chapters(db: Session, project_id: str) -> List[ChapterDB]:
        return db.query(ChapterDB).filter_by(
            project_id=project_id,
        ).order_by(ChapterDB.chapter_num).all()

    @staticmethod
    def soft_delete_chapter(db: Session, project_id: str, chapter_num: int) -> bool:
        chapter = ChapterManager.get_chapter(db, project_id, chapter_num)
        if not chapter:
            return False
        chapter.status = "deleted"
        chapter.updated_at = datetime.now(timezone.utc)
        db.flush()
        return True

    @staticmethod
    def process_chapter_async(
        project_id: str, chapter_num: int, ontology: Dict,
    ) -> str:
        """啟動後台線程處理章節（NER → 圖譜更新），返回 task_id"""
        task_manager = TaskManager()
        task_id = task_manager.create_task(f"處理章節 {chapter_num}")

        def _worker():
            chapter_logger = get_logger('storyforge.chapter_worker')
            try:
                task_manager.update_task(
                    task_id, status=TaskStatus.PROCESSING, message="開始處理章節...",
                )

                with SessionLocal() as db:
                    chapter = ChapterManager.get_chapter(db, project_id, chapter_num)
                    if not chapter:
                        raise ValueError(f"章節不存在: {project_id}/{chapter_num}")

                    # Step 1: extracting
                    if not _transition_status(chapter.status, "extracting"):
                        raise ValueError(f"狀態不允許: {chapter.status} → extracting")
                    chapter.status = "extracting"
                    db.commit()

                    text = chapter.raw_text
                    chapter_logger.info(f"[{task_id}] 文本提取完成, {len(text)} 字符")

                    # Step 2: NER
                    task_manager.update_task(task_id, message="執行 NER 提取...", progress=30)

                    if not _transition_status(chapter.status, "ner_done"):
                        raise ValueError(f"狀態不允許: {chapter.status} → ner_done")

                    novel_graph = NovelGraph()
                    existing_nodes = novel_graph.list_nodes(db, project_id)
                    existing_dicts = [
                        {"name": n.name, "type": n.type} for n in existing_nodes
                    ]

                    ner_result = LLMNERExtractor.extract(
                        text=text,
                        ontology=ontology,
                        existing_entities=existing_dicts,
                        chapter_num=chapter_num,
                    )

                    chapter.ner_result_json = json.dumps(ner_result, ensure_ascii=False)
                    chapter.status = "ner_done"
                    db.commit()

                    chapter_logger.info(
                        f"[{task_id}] NER 完成: "
                        f"{len(ner_result.get('new_entities', []))} entities, "
                        f"{len(ner_result.get('new_relationships', []))} relationships"
                    )

                    # Step 3: 圖譜更新
                    task_manager.update_task(task_id, message="更新圖譜...", progress=70)

                    if not _transition_status(chapter.status, "graph_updated"):
                        raise ValueError(f"狀態不允許: {chapter.status} → graph_updated")

                    stats = novel_graph.apply_ner_result(
                        db, project_id, chapter_num, ner_result,
                    )
                    chapter.status = "graph_updated"
                    chapter.updated_at = datetime.now(timezone.utc)
                    db.commit()

                    task_manager.update_task(
                        task_id,
                        status=TaskStatus.COMPLETED,
                        message="章節處理完成",
                        progress=100,
                        result={
                            "project_id": project_id,
                            "chapter_num": chapter_num,
                            "ner_stats": {
                                "entities_found": len(ner_result.get("new_entities", [])),
                                "relationships_found": len(ner_result.get("new_relationships", [])),
                            },
                            "graph_stats": stats,
                        },
                    )

            except Exception as e:
                chapter_logger.error(f"[{task_id}] 章節處理失敗: {traceback.format_exc()}")
                try:
                    with SessionLocal() as db:
                        chapter = ChapterManager.get_chapter(db, project_id, chapter_num)
                        if chapter:
                            chapter.status = "failed"
                            chapter.error_message = str(e)
                            chapter.updated_at = datetime.now(timezone.utc)
                            db.commit()
                except Exception:
                    pass

                task_manager.update_task(
                    task_id,
                    status=TaskStatus.FAILED,
                    message=f"章節處理失敗: {str(e)}",
                    error=traceback.format_exc(),
                )

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return task_id
