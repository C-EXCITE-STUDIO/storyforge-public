"""
InspirationIncubator — 靈感孵化器

分析研究素材的語義關聯，建立 research_edges，
識別與已有 graph_nodes 的連結，建議設定發展方向。
"""

import json
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ...models.database import ResearchNodeDB, ResearchEdgeDB, GraphNodeDB
from ...utils.llm_utils import async_call_llm
from ...utils.logger import get_logger

logger = get_logger('storyforge.incubator')


class InspirationIncubator:
    """靈感孵化器 — 分析研究素材的語義關聯"""

    async def analyze(
        self,
        db: Session,
        project_id: str,
        file_paths: Optional[List[str]] = None,
        max_nodes: int = 20,
    ) -> Dict[str, Any]:
        """
        分析研究素材，建立關聯 edges。

        Args:
            db: SQLAlchemy session
            project_id: 項目 ID
            file_paths: 指定文件路徑（None = 自動取 status='raw' 的前 max_nodes 個）
            max_nodes: 最大處理節點數

        Returns:
            {nodes_processed, edges_created, suggestions, incubated_node_ids}
        """
        # 1. 取得目標節點
        if file_paths:
            nodes = db.query(ResearchNodeDB).filter(
                ResearchNodeDB.project_id == project_id,
                ResearchNodeDB.source_file.in_(
                    self._resolve_source_file_ids(db, project_id, file_paths)
                ),
            ).limit(max_nodes).all()
        else:
            nodes = db.query(ResearchNodeDB).filter_by(
                project_id=project_id,
                status="raw",
            ).order_by(ResearchNodeDB.created_at.desc()).limit(max_nodes).all()

        if not nodes:
            return {
                "nodes_processed": 0,
                "edges_created": 0,
                "suggestions": [],
                "incubated_node_ids": [],
            }

        logger.info(f"Incubator: processing {len(nodes)} research nodes")

        # 2. LLM 提取關鍵概念摘要
        summaries = await self._extract_summaries(nodes)

        # 3. LLM 批量判斷語義相似度 → 建立 edges
        edges_created = await self._build_edges(db, project_id, nodes, summaries)

        # 4. 識別與已有 graph_nodes 的關聯 → 生成建議
        suggestions = await self._find_setting_suggestions(db, project_id, nodes, summaries)

        # 5. 更新節點狀態為 incubating
        incubated_ids = []
        for node in nodes:
            node.status = "incubating"
            incubated_ids.append(node.id)

        db.flush()

        return {
            "nodes_processed": len(nodes),
            "edges_created": edges_created,
            "suggestions": suggestions,
            "incubated_node_ids": incubated_ids,
        }

    # ────────── 私有方法 ──────────

    def _resolve_source_file_ids(
        self, db: Session, project_id: str, file_paths: List[str],
    ) -> List[str]:
        """從 VaultFileDB relative_path 找到已關聯的 node_id"""
        from ...models.database import VaultFileDB
        records = db.query(VaultFileDB).filter(
            VaultFileDB.project_id == project_id,
            VaultFileDB.relative_path.in_(file_paths),
        ).all()
        return [r.node_id for r in records if r.node_id]

    async def _extract_summaries(
        self, nodes: List[ResearchNodeDB],
    ) -> Dict[str, str]:
        """LLM 提取每個節點的關鍵概念摘要"""
        node_descriptions = []
        for n in nodes:
            snippet = (n.content or "")[:500]
            node_descriptions.append(f"[{n.id}] {n.title}:\n{snippet}")

        prompt_text = "\n---\n".join(node_descriptions)

        result = await async_call_llm(
            system_prompt=(
                "你是研究素材分析助手。對每個研究節點，提取 3-5 個核心關鍵概念。"
                "輸出 JSON 格式：{\"summaries\": {\"node_id\": \"概念1, 概念2, ...\"}}"
            ),
            user_prompt=f"分析以下研究素材：\n\n{prompt_text}",
            expect_json=True,
        )

        summaries = {}
        if result and "summaries" in result:
            summaries = result["summaries"]

        # 確保每個節點都有摘要（fallback 到標題）
        for n in nodes:
            if n.id not in summaries:
                summaries[n.id] = n.title

        return summaries

    async def _build_edges(
        self,
        db: Session,
        project_id: str,
        nodes: List[ResearchNodeDB],
        summaries: Dict[str, str],
    ) -> int:
        """LLM 批量判斷語義相似度，建立 research_edges"""
        if len(nodes) < 2:
            return 0

        # 構建候選矩陣提示
        pairs_text = ""
        for i, n_a in enumerate(nodes):
            for j, n_b in enumerate(nodes):
                if i < j:
                    pairs_text += (
                        f"({n_a.id}, {n_b.id}): "
                        f"\"{summaries.get(n_a.id, n_a.title)}\" vs "
                        f"\"{summaries.get(n_b.id, n_b.title)}\"\n"
                    )

        result = await async_call_llm(
            system_prompt=(
                "你是語義分析助手。判斷每對研究素材的語義關聯。"
                "只返回有明確關聯的配對。"
                "輸出 JSON：{\"edges\": [{\"source\": \"id\", \"target\": \"id\", "
                "\"relation_type\": \"related_to|inspires|derives_from|supports|contradicts\", "
                "\"strength\": 0.0-1.0, \"evidence\": \"簡述原因\"}]}"
            ),
            user_prompt=f"判斷以下配對的語義關聯：\n\n{pairs_text}",
            expect_json=True,
        )

        if not result or "edges" not in result:
            return 0

        edges_created = 0
        for edge_data in result["edges"]:
            source_id = edge_data.get("source")
            target_id = edge_data.get("target")
            if not source_id or not target_id or source_id == target_id:
                continue

            # 檢查是否已存在
            existing = db.query(ResearchEdgeDB).filter_by(
                project_id=project_id,
                source_id=source_id,
                target_id=target_id,
                relation_type=edge_data.get("relation_type", "related_to"),
            ).first()
            if existing:
                continue

            import uuid
            edge = ResearchEdgeDB(
                id=f"re_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                source_id=source_id,
                target_id=target_id,
                relation_type=edge_data.get("relation_type", "related_to"),
                strength=edge_data.get("strength"),
                evidence=edge_data.get("evidence"),
            )
            db.add(edge)
            edges_created += 1

        db.flush()
        return edges_created

    async def _find_setting_suggestions(
        self,
        db: Session,
        project_id: str,
        nodes: List[ResearchNodeDB],
        summaries: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        """識別研究素材與已有 graph_nodes 的關聯，建議設定發展方向"""
        # 取得已有的設定節點（type=rule 的法則 + 其他設定）
        graph_nodes = db.query(GraphNodeDB).filter(
            GraphNodeDB.project_id == project_id,
            GraphNodeDB.is_deleted == False,
        ).limit(50).all()

        if not graph_nodes or not nodes:
            return []

        settings_text = "\n".join(
            f"[{gn.id}] ({gn.type}) {gn.name}: {(gn.description or '')[:200]}"
            for gn in graph_nodes
        )

        research_text = "\n".join(
            f"[{n.id}] ({n.node_type}) {n.title}: {summaries.get(n.id, n.title)}"
            for n in nodes
        )

        result = await async_call_llm(
            system_prompt=(
                "你是創作顧問。分析研究素材與已有設定的關聯。"
                "建議哪些研究素材可以發展成哪些正式設定。"
                "輸出 JSON：{\"suggestions\": [{\"research_node_id\": \"id\", "
                "\"title\": \"素材標題\", "
                "\"suggested_settings\": ["
                "{\"graph_node_id\": \"id或null\", \"setting_name\": \"建議的設定名\", "
                "\"reason\": \"為什麼\"}"
                "]}]}"
            ),
            user_prompt=(
                f"已有設定：\n{settings_text}\n\n"
                f"研究素材：\n{research_text}"
            ),
            expect_json=True,
        )

        if not result or "suggestions" not in result:
            return []

        return result["suggestions"]
