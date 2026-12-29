"""
VaultScanner — Obsidian Vault 掃描與同步服務

掃描 Obsidian vault 目錄中的 markdown 文件，
將結構化文件（角色/場景/勢力等）直接寫入圖譜，
將章節文件通過 NER pipeline 增量同步到知識圖譜。
"""

import hashlib
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable

import yaml
from sqlalchemy.orm import Session

from ..models.database import (
    VaultFileDB, ChapterDB, SessionLocal, ResearchNodeDB,
    CharacterProfileDB, LocationDB, FactionDB, EventDB,
    WorldLawDB, StoryPropDB, CharacterRelationshipDB,
    GraphEdgeDB,
)
from ..services.novel_graph import NovelGraph
from ..services.chapter_manager import LLMNERExtractor
from ..services.text_processor import TextProcessor
from ..utils.frontmatter_parser import parse_frontmatter
from ..utils.logger import get_logger

logger = get_logger('storyforge.vault_scanner')

# ────────── 目錄名 → 文件類型映射 ──────────

DIRECTORY_ALIASES = {
    # ── Schema v0.1-draft 目錄結構映射 ──
    # 新結構使用編號前綴：01_Character, 02_Location, ...
    # 同時保留舊中文名稱的映射，向後兼容

    # Character（角色）
    "01_Character": "character",
    "01_角色": "character",
    "角色": "character",
    "人物": "character",

    # Location（地點/場景）
    "02_Location": "location",
    "02_地點": "location",
    "世界觀": "location",
    "世界": "location",
    "設定": "location",
    "場景": "location",
    "地點": "location",
    "场景": "location",
    "地点": "location",

    # Faction（勢力/組織）
    "03_Faction": "faction",
    "03_勢力": "faction",
    "勢力": "faction",
    "阵营": "faction",
    "組織": "faction",
    "组织": "faction",

    # Event（事件）
    "04_Event": "event",
    "04_事件": "event",
    "事件": "event",

    # WorldLaw（世界法則）
    "05_WorldLaw": "world_law",
    "05_世界法則": "world_law",
    "規則": "world_law",
    "法则": "world_law",
    "法則": "world_law",

    # StoryProp（故事道具/伏筆）
    "06_StoryProp": "story_prop",
    "06_道具": "story_prop",
    "物品": "item",
    "道具": "item",

    # Relationship（角色關係）
    "07_Relationship": "relationship",
    "07_關係": "relationship",

    # Timeline（時間線/故事線）
    "08_Timeline": "timeline",
    "08_時間線": "timeline",

    # Chapter（章節）
    "章節": "chapter",
    "章节": "chapter",

    # Outline（大綱）
    "大綱": "outline",
    "大纲": "outline",

    # Legacy aliases（向後兼容）
    "setting": "location",
    "rule": "world_law",

    # Research（研究素材）
    "研究": "research",
    "04_研究": "research",
    "靈感": "research",
    "參考資料": "research",
    "參考": "research",
}

# 可直接同步到圖譜的結構化文件類型
# location / world_law 是 v0.1-draft 新增的 Schema 類型
# setting / rule 保留向後兼容
STRUCTURED_TYPES = {
    "character", "faction", "item",
    "location", "setting",          # setting → location 的舊名
    "world_law", "rule",            # rule → world_law 的舊名
    "event", "story_prop",          # v0.1-draft 新增
    "relationship", "timeline",     # v0.1-draft 新增
}


@dataclass
class VaultFileEntry:
    """Vault 中發現的一個文件"""
    relative_path: str
    absolute_path: str
    file_modified: Optional[datetime] = None
    metadata: Dict[str, Any] = None
    content: str = ""


class VaultScanner:
    """Obsidian Vault 掃描器"""

    def __init__(self):
        self.novel_graph = NovelGraph()

    # ────────── 公共接口 ──────────

    def scan_vault(
        self,
        db: Session,
        project_id: str,
        vault_path: str,
        ontology: Optional[Dict[str, Any]] = None,
        progress_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        全量掃描 vault，增量同步到圖譜。

        Args:
            db: SQLAlchemy session
            project_id: 項目 ID
            vault_path: vault 根目錄絕對路徑
            ontology: 本體定義（章節 NER 需要）
            progress_callback: 進度回調 (message, ratio)

        Returns:
            掃描統計 {total, synced, errors, skipped, deleted}
        """
        # 讀取 config
        config = self._load_vault_config(vault_path)

        # 發現文件
        entries = self._discover_files(vault_path)
        logger.info(f"Vault scan: discovered {len(entries)} files in {vault_path}")

        # 獲取已有文件記錄
        existing_records = self._get_existing_records(db, project_id)
        current_paths = set()

        stats = {"total": len(entries), "synced": 0, "errors": 0, "skipped": 0, "deleted": 0}

        for idx, entry in enumerate(entries):
            current_paths.add(entry.relative_path)

            try:
                # 解析 frontmatter
                with open(entry.absolute_path, 'r', encoding='utf-8') as f:
                    raw_text = f.read()
                parsed = parse_frontmatter(raw_text)
                entry.metadata = parsed.metadata
                entry.content = parsed.content

                # 分類
                category = self._categorize_file(entry, config)

                # 計算 hash
                content_hash = self._compute_content_hash(raw_text)

                # 檢查是否需要同步
                existing = existing_records.get(entry.relative_path)
                if existing and existing.content_hash == content_hash:
                    stats["skipped"] += 1
                    continue

                # 同步
                if category in STRUCTURED_TYPES:
                    self._sync_structured_file(db, project_id, entry, category, content_hash, existing)
                elif category == "chapter":
                    self._sync_chapter_file(
                        db, project_id, entry, content_hash, existing,
                        ontology=ontology,
                    )
                elif category == "research":
                    self._sync_research_file(db, project_id, entry, content_hash, existing)
                else:
                    # outline / other: 僅記錄
                    self._upsert_vault_record(
                        db, project_id, entry, category, content_hash,
                        sync_status="synced",
                    )

                stats["synced"] += 1

            except Exception as e:
                logger.error(f"Failed to sync {entry.relative_path}: {e}")
                stats["errors"] += 1
                # 記錄錯誤
                self._upsert_vault_record(
                    db, project_id, entry,
                    category=self._categorize_file(entry, config),
                    content_hash="",
                    sync_status="error",
                    sync_error=str(e),
                )

            # 進度回調
            if progress_callback:
                ratio = (idx + 1) / len(entries)
                progress_callback(f"同步文件 {idx + 1}/{len(entries)}", ratio)

        # 偵測刪除
        deleted_count = self._detect_deletions(db, project_id, current_paths)
        stats["deleted"] = deleted_count

        db.commit()
        logger.info(f"Vault scan done: {stats}")
        return stats

    def get_scan_status(self, db: Session, project_id: str) -> Dict[str, Any]:
        """獲取掃描狀態摘要"""
        records = db.query(VaultFileDB).filter_by(project_id=project_id).all()

        synced = sum(1 for r in records if r.sync_status == "synced")
        pending = sum(1 for r in records if r.sync_status == "pending")
        errors = sum(1 for r in records if r.sync_status == "error")

        last_scan = max(
            (r.updated_at for r in records if r.updated_at),
            default=None,
        )

        # 從文件系統讀取 vault_path
        from ..models.project import ProjectManager
        project = ProjectManager.get_project(project_id)
        vault_path = project.vault_path if project else None

        return {
            "total_files": len(records),
            "synced": synced,
            "pending": pending,
            "errors": errors,
            "last_scan_time": last_scan.isoformat() if last_scan else None,
            "vault_path": vault_path,
        }

    def list_vault_files(self, db: Session, project_id: str) -> List[Dict[str, Any]]:
        """列出所有 vault 文件及同步狀態"""
        records = db.query(VaultFileDB).filter_by(
            project_id=project_id,
        ).order_by(VaultFileDB.relative_path).all()

        return [
            {
                "relative_path": r.relative_path,
                "category": r.file_category,
                "sync_status": r.sync_status,
                "content_hash": r.content_hash,
                "node_id": r.node_id,
                "chapter_num": r.chapter_num,
                "error": r.sync_error,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in records
        ]

    # ────────── 文件發現 ──────────

    def _discover_files(self, vault_path: str) -> List[VaultFileEntry]:
        """遞迴掃描 vault 目錄，返回所有 .md 文件"""
        entries = []

        for root, dirs, files in os.walk(vault_path):
            # 跳過隱藏目錄和 .obsidian
            dirs[:] = [d for d in dirs if not d.startswith('.')]

            for fname in files:
                if not fname.endswith('.md'):
                    continue

                abs_path = os.path.join(root, fname)
                rel_path = os.path.relpath(abs_path, vault_path)

                # 跳過 .storyforge 目錄下的文件
                if rel_path.startswith('.storyforge'):
                    continue

                mtime = None
                try:
                    mtime_ts = os.path.getmtime(abs_path)
                    mtime = datetime.fromtimestamp(mtime_ts)
                except OSError:
                    pass

                entries.append(VaultFileEntry(
                    relative_path=rel_path,
                    absolute_path=abs_path,
                    file_modified=mtime,
                ))

        return entries

    # ────────── 文件分類 ──────────

    def _categorize_file(self, entry: VaultFileEntry, config: Dict) -> str:
        """
        文件類型判定優先級：
        1. frontmatter.type（最高優先）
        2. config.yaml directory_aliases
        3. 目錄名匹配
        4. 默認 other
        """
        # 1. frontmatter.type
        meta = entry.metadata or {}
        fm_type = meta.get("type", "").strip().lower()
        if fm_type:
            return fm_type

        # 2. config directory_aliases
        config_aliases = config.get("directory_aliases", {})
        rel_path = entry.relative_path

        # 3. 目錄名匹配
        parts = rel_path.replace("\\", "/").split("/")
        if len(parts) > 1:
            # 檢查 config aliases
            dir_name = parts[0]
            if dir_name in config_aliases:
                return config_aliases[dir_name]
            # 檢查內建 aliases
            if dir_name in DIRECTORY_ALIASES:
                return DIRECTORY_ALIASES[dir_name]

        return "other"

    # ────────── 結構化文件同步 ──────────

    def _sync_structured_file(
        self,
        db: Session,
        project_id: str,
        entry: VaultFileEntry,
        category: str,
        content_hash: str,
        existing: Optional[VaultFileDB],
    ) -> Optional[str]:
        """
        結構化文件（角色/場景/勢力/物品/規則）直接寫入圖譜。

        Returns:
            node_id
        """
        meta = entry.metadata or {}
        name = meta.get("name", "").strip()
        if not name:
            # 嘗試從文件名推斷
            name = os.path.splitext(os.path.basename(entry.relative_path))[0]

        description = entry.content.strip() or meta.get("description", "")

        # 收集 attributes（排除系統保留字）
        system_keys = {"type", "name", "description"}
        attributes = {k: v for k, v in meta.items() if k not in system_keys}

        if existing and existing.node_id:
            # 更新已有節點
            node = self.novel_graph.get_node(db, existing.node_id)
            if node:
                self.novel_graph.update_node(
                    db, existing.node_id,
                    name=name,
                    description=description,
                    attributes=attributes if attributes else None,
                )
                node_id = existing.node_id
            else:
                # 節點被刪除了，重建
                node_id = None
        else:
            node_id = None

        if not node_id:
            # 檢查是否已有同名同類型節點
            existing_node = self.novel_graph.find_node_by_name(db, project_id, name, category)
            if existing_node:
                # 更新
                self.novel_graph.update_node(
                    db, existing_node.id,
                    description=description,
                    attributes=attributes if attributes else None,
                )
                node_id = existing_node.id
            else:
                # 新建
                node = self.novel_graph.add_node(
                    db, project_id, name, category,
                    description=description,
                    attributes=attributes if attributes else None,
                    confidence=1.0,
                )
                node_id = node.id

        # 更新 VaultFileDB
        self._upsert_vault_record(
            db, project_id, entry, category, content_hash,
            sync_status="synced",
            node_id=node_id,
        )

        # 同步寫入專用表（LocationDB / FactionDB / EventDB / WorldLawDB / StoryPropDB）
        self._sync_specialized_table(db, project_id, node_id, name, category, meta, description)

        return node_id

    # ────────── 專用表同步 ──────────

    def _sync_specialized_table(
        self,
        db: Session,
        project_id: str,
        node_id: str,
        name: str,
        category: str,
        meta: Dict[str, Any],
        description: str,
    ):
        """
        在 GraphNodeDB 寫入完成後，同步寫入對應的專用表。
        專用表提供型別化列，支援高效查詢/篩選/排序。

        查找邏輯：先按 project_id + name/field 查找已有記錄，
        有則更新，無則新建。GraphNodeDB 為主，專用表為輔。
        """
        try:
            if category == "character":
                self._sync_character_table(db, project_id, node_id, name, meta, description)
            elif category in ("location", "setting"):
                self._sync_location_table(db, project_id, node_id, name, meta, description)
            elif category == "faction":
                self._sync_faction_table(db, project_id, node_id, name, meta, description)
            elif category == "event":
                self._sync_event_table(db, project_id, node_id, name, meta, description)
            elif category in ("world_law", "rule"):
                self._sync_worldlaw_table(db, project_id, node_id, name, meta, description)
            elif category == "story_prop":
                self._sync_storyprop_table(db, project_id, node_id, name, meta, description)
            elif category == "relationship":
                self._sync_relationship_table(db, project_id, node_id, name, meta)
        except Exception as e:
            # 專用表寫入失敗不影響主流程（GraphNodeDB 已寫入）
            logger.warning(f"Specialized table sync failed for {name} ({category}): {e}")

    def _sync_character_table(self, db, project_id, node_id, name, meta, description):
        """同步角色到 CharacterProfileDB"""
        record = db.query(CharacterProfileDB).filter_by(
            project_id=project_id, name=name,
        ).first()

        # 準備欄位值
        fields = {
            "aliases": meta.get("aliases"),
            "age": meta.get("age"),
            "gender": meta.get("gender"),
            "occupation": meta.get("occupation"),
            "role_in_story": meta.get("role"),
            "status": meta.get("status", "active"),
            "appearance": meta.get("appearance"),
            "faction_id": meta.get("faction"),
            # P0 因果鏈
            "ghost_wound": meta.get("ghost_wound"),
            "core_lie": meta.get("core_lie"),
            "external_want": meta.get("external_want"),
            "internal_need": meta.get("internal_need"),
            "arc_type": meta.get("arc_type"),
            # P1 聲音差異化
            "enneagram_type": meta.get("enneagram_type"),
            "vocabulary_level": meta.get("vocabulary_level"),
            "sentence_style": meta.get("sentence_style"),
            "perception_focus": meta.get("perception_focus"),
        }
        # 只更新有值的欄位（避免覆蓋已有值）
        update_fields = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = CharacterProfileDB(
                id=f"cp_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                name=name,
                identity=description[:500] if description else name,
                beliefs=meta.get("beliefs", []) or [],
                long_term_goal=meta.get("long_term_goal", "") or "",
                **update_fields,
            )
            db.add(record)
        db.flush()

    def _sync_location_table(self, db, project_id, node_id, name, meta, description):
        """同步地點到 LocationDB"""
        record = db.query(LocationDB).filter_by(
            project_id=project_id, name=name,
        ).first()

        fields = {
            "parent_id": meta.get("parent"),
            "location_type": meta.get("location_type"),
            "description": description[:500] if description else meta.get("description", ""),
            "tags": meta.get("tags"),
            "atmosphere": meta.get("atmosphere"),
            "narrative_function": meta.get("narrative_function"),
            "status": meta.get("status", "active"),
            "associated_events": meta.get("associated_events"),
            "associated_characters": meta.get("associated_characters"),
        }
        update_fields = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = LocationDB(
                id=f"loc_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                name=name,
                **update_fields,
            )
            db.add(record)
        db.flush()

    def _sync_faction_table(self, db, project_id, node_id, name, meta, description):
        """同步勢力到 FactionDB"""
        record = db.query(FactionDB).filter_by(
            project_id=project_id, name=name,
        ).first()

        fields = {
            "ideology": meta.get("ideology"),
            "goals": meta.get("goals"),
            "allies": meta.get("allies"),
            "enemies": meta.get("enemies"),
            "structure": meta.get("structure"),
            "members": meta.get("members"),
            "territory": meta.get("territory"),
            "resources": meta.get("resources"),
            "faction_status": meta.get("status", "active"),
        }
        update_fields = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = FactionDB(
                id=f"fct_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                name=name,
                **update_fields,
            )
            db.add(record)
        db.flush()

    def _sync_event_table(self, db, project_id, node_id, name, meta, description):
        """同步事件到 EventDB"""
        record = db.query(EventDB).filter_by(
            project_id=project_id, title=meta.get("title", name),
        ).first()

        title = meta.get("title", name)
        fields = {
            "event_time": meta.get("event_time"),
            "location_id": meta.get("location"),
            "description": description[:500] if description else meta.get("description", ""),
            "consequences": meta.get("consequences"),
            "world_line_id": meta.get("world_line_id", "main"),
            "cycle_index": meta.get("cycle_index", 0),
            "participants": meta.get("participants"),
            "trigger": meta.get("trigger"),
            "status": meta.get("status", "planned"),
        }
        update_fields = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = EventDB(
                id=f"evt_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                title=title,
                **update_fields,
            )
            db.add(record)
        db.flush()

    def _sync_worldlaw_table(self, db, project_id, node_id, name, meta, description):
        """同步世界法則到 WorldLawDB"""
        law_name = meta.get("law_name") or meta.get("name", name)
        record = db.query(WorldLawDB).filter_by(
            project_id=project_id, law_name=law_name,
        ).first()

        content = meta.get("content", "") or (description[:500] if description else "")
        # Ensure content is never empty for new records
        if not content:
            content = law_name
        fields = {
            "content": content,
            "punishment": meta.get("punishment"),
            "category": meta.get("category"),
            "scope": meta.get("scope"),
            "narrative_impact": meta.get("narrative_impact"),
            "status": meta.get("status", "active"),
        }
        update_fields = {k: v for k, v in fields.items() if v is not None and v != ""}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = WorldLawDB(
                project_id=project_id,
                law_name=law_name,
                **update_fields,
            )
            db.add(record)
        db.flush()

    def _sync_storyprop_table(self, db, project_id, node_id, name, meta, description):
        """同步故事道具到 StoryPropDB"""
        record = db.query(StoryPropDB).filter_by(
            project_id=project_id, name=name,
        ).first()

        fields = {
            "description": description[:500] if description else meta.get("description", ""),
            "current_owner": meta.get("current_owner"),
            "foreshadow_depth": meta.get("foreshadow_depth", 0),
            "is_resolved": 1 if meta.get("is_resolved") else 0,
            "origin": meta.get("origin"),
            "previous_owners": meta.get("previous_owners"),
            "plant_chapter": meta.get("plant_chapter"),
            "payoff_chapter": meta.get("payoff_chapter"),
            "narrative_function": meta.get("narrative_function"),
        }
        update_fields = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = StoryPropDB(
                project_id=project_id,
                name=name,
                **update_fields,
            )
            db.add(record)
        db.flush()

    def _sync_relationship_table(self, db, project_id, node_id, name, meta):
        """同步角色關係到 CharacterRelationshipDB，並創建 GraphEdgeDB"""
        source = meta.get("source")
        target = meta.get("target")
        if not source or not target:
            return

        # 查找是否已有此關係（雙向檢查）
        record = db.query(CharacterRelationshipDB).filter_by(
            project_id=project_id,
            source_character_id=source,
            target_character_id=target,
        ).first()

        fields = {
            "relationship_type": meta.get("relationship_type"),
            "power_balance": float(meta["power_balance"]) if meta.get("power_balance") is not None else None,
            "history": meta.get("history"),
            "current_state": meta.get("current_state"),
        }
        # trust/fear/affection 在 DB 中是 Integer 0-100，vault 模板是 float 0-1
        for field_name in ("trust", "fear", "affection"):
            val = meta.get(field_name)
            if val is not None:
                fields[field_name] = int(float(val) * 100)

        update_fields = {k: v for k, v in fields.items() if v is not None and v != ""}

        if record:
            for k, v in update_fields.items():
                setattr(record, k, v)
        else:
            record = CharacterRelationshipDB(
                project_id=project_id,
                source_character_id=source,
                target_character_id=target,
                **update_fields,
            )
            db.add(record)
        db.flush()

        # 創建 GraphEdgeDB：根據 source/target 名字查找 GraphNodeDB
        rel_type = meta.get("relationship_type", "RELATED_TO")
        source_node = self.novel_graph.find_node_by_name(db, project_id, source)
        target_node = self.novel_graph.find_node_by_name(db, project_id, target)

        if source_node and target_node:
            # 檢查是否已有此邊
            existing_edge = db.query(GraphEdgeDB).filter_by(
                project_id=project_id,
                source_node_id=source_node.id,
                target_node_id=target_node.id,
                relationship_type=rel_type,
                is_deleted=False,
            ).first()

            if not existing_edge:
                import uuid as _uuid
                edge = GraphEdgeDB(
                    id=f"ge_{_uuid.uuid4().hex[:12]}",
                    project_id=project_id,
                    source_node_id=source_node.id,
                    target_node_id=target_node.id,
                    relationship_type=rel_type,
                    description=meta.get("current_state", meta.get("history", "")),
                    confidence=1.0,
                )
                db.add(edge)
                db.flush()
                logger.info(f"Created graph edge: {source} --[{rel_type}]--> {target}")
        else:
            logger.warning(f"跳過 GraphEdge：找不到節點 source={source}({bool(source_node)}) target={target}({bool(target_node)})")

    # ────────── 章節文件同步 ──────────

    def _sync_chapter_file(
        self,
        db: Session,
        project_id: str,
        entry: VaultFileEntry,
        content_hash: str,
        existing: Optional[VaultFileDB],
        ontology: Optional[Dict[str, Any]] = None,
    ):
        """
        章節文件：寫入 ChapterDB → 觸發 NER → 圖譜。
        """
        meta = entry.metadata or {}
        chapter_num = meta.get("chapter_num")

        # 從文件名推斷章節號
        if chapter_num is None:
            chapter_num = self._extract_chapter_num(entry.relative_path)

        if chapter_num is None:
            logger.warning(f"Cannot determine chapter_num for {entry.relative_path}, skipping NER")
            self._upsert_vault_record(
                db, project_id, entry, "chapter", content_hash,
                sync_status="synced",
            )
            return

        text = entry.content.strip()
        if not text:
            logger.warning(f"Empty chapter content: {entry.relative_path}")
            self._upsert_vault_record(
                db, project_id, entry, "chapter", content_hash,
                sync_status="synced",
                chapter_num=chapter_num,
            )
            return

        # 寫入/更新 ChapterDB
        chapter = db.query(ChapterDB).filter_by(
            project_id=project_id, chapter_num=chapter_num,
        ).first()

        if chapter:
            chapter.raw_text = text
            chapter.status = "uploaded"
            chapter.error_message = None
        else:
            chapter = ChapterDB(
                id=f"ch_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                chapter_num=chapter_num,
                raw_text=text,
                status="uploaded",
            )
            db.add(chapter)

        db.flush()

        # 如果有 ontology，觸發 NER
        if ontology:
            try:
                preprocessed = TextProcessor.preprocess_text(text)
                existing_entities = [
                    {"name": n.name, "type": n.type}
                    for n in self.novel_graph.list_nodes(db, project_id)
                ]

                ner_result = LLMNERExtractor.extract(
                    text=preprocessed,
                    ontology=ontology,
                    existing_entities=existing_entities,
                    chapter_num=chapter_num,
                )

                self.novel_graph.apply_ner_result(db, project_id, chapter_num, ner_result)
                chapter.status = "graph_updated"

                if ner_result:
                    chapter.ner_result_json = __import__('json').dumps(
                        ner_result, ensure_ascii=False,
                    )

            except Exception as e:
                logger.error(f"NER failed for chapter {chapter_num}: {e}")
                chapter.status = "failed"
                chapter.error_message = str(e)
        else:
            # 無 ontology，僅記錄文本
            chapter.status = "uploaded"
            logger.info(f"Chapter {chapter_num} stored (no ontology, NER skipped)")

        # 更新 VaultFileDB
        self._upsert_vault_record(
            db, project_id, entry, "chapter", content_hash,
            sync_status="synced",
            chapter_num=chapter_num,
        )

    # ────────── 刪除偵測 ──────────

    def _detect_deletions(
        self, db: Session, project_id: str, current_paths: set,
    ) -> int:
        """偵測 vault 中已刪除的文件，軟刪除圖譜節點"""
        records = db.query(VaultFileDB).filter_by(project_id=project_id).all()
        deleted = 0

        for record in records:
            if record.relative_path not in current_paths:
                # 軟刪除關聯的圖譜節點
                if record.node_id:
                    self.novel_graph.update_node(db, record.node_id, is_deleted=True)

                # 刪除 VaultFileDB 記錄
                db.delete(record)
                deleted += 1
                logger.info(f"Deleted vault record: {record.relative_path}")

        return deleted

    # ────────── 工具方法 ──────────

    @staticmethod
    def _compute_content_hash(content: str) -> str:
        """計算 SHA-256 內容哈希"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()

    @staticmethod
    def _load_vault_config(vault_path: str) -> Dict[str, Any]:
        """讀取 .storyforge/config.yaml"""
        config_path = os.path.join(vault_path, '.storyforge', 'config.yaml')
        if not os.path.exists(config_path):
            return {}

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f) or {}
            return config
        except Exception as e:
            logger.warning(f"Failed to load vault config: {e}")
            return {}

    @staticmethod
    def _extract_chapter_num(relative_path: str) -> Optional[int]:
        """從文件名推斷章節號"""
        fname = os.path.basename(relative_path)

        # 匹配 "第一章", "第1章", "Chapter 1" 等
        patterns = [
            r'第([零一二三四五六七八九十百千\d]+)章',
            r'[Cc]hapter\s*(\d+)',
            r'(\d+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, fname)
            if match:
                num_str = match.group(1)
                # 中文數字轉換
                cn_map = {
                    "零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
                    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
                    "十": 10, "百": 100, "千": 1000,
                }
                if num_str.isdigit():
                    return int(num_str)
                # 簡單中文數字
                if all(c in cn_map for c in num_str):
                    result = 0
                    for c in num_str:
                        result = result * 10 + cn_map[c]
                    if result > 0:
                        return result

        return None

    def _get_existing_records(
        self, db: Session, project_id: str,
    ) -> Dict[str, VaultFileDB]:
        """獲取已有的 vault 文件記錄"""
        records = db.query(VaultFileDB).filter_by(project_id=project_id).all()
        return {r.relative_path: r for r in records}

    def _upsert_vault_record(
        self,
        db: Session,
        project_id: str,
        entry: VaultFileEntry,
        category: str,
        content_hash: str,
        sync_status: str = "pending",
        sync_error: Optional[str] = None,
        node_id: Optional[str] = None,
        chapter_num: Optional[int] = None,
    ):
        """創建或更新 VaultFileDB 記錄"""
        existing = db.query(VaultFileDB).filter_by(
            project_id=project_id,
            relative_path=entry.relative_path,
        ).first()

        if existing:
            existing.file_category = category
            existing.content_hash = content_hash
            existing.sync_status = sync_status
            existing.sync_error = sync_error
            existing.file_modified = entry.file_modified
            existing.updated_at = datetime.utcnow()
            if node_id:
                existing.node_id = node_id
            if chapter_num is not None:
                existing.chapter_num = chapter_num
        else:
            record = VaultFileDB(
                id=f"vf_{uuid.uuid4().hex[:12]}",
                project_id=project_id,
                relative_path=entry.relative_path,
                file_category=category,
                content_hash=content_hash,
                sync_status=sync_status,
                sync_error=sync_error,
                node_id=node_id,
                chapter_num=chapter_num,
                file_modified=entry.file_modified,
            )
            db.add(record)

        db.flush()

    def _sync_research_file(
        self,
        db: Session,
        project_id: str,
        entry: VaultFileEntry,
        content_hash: str,
        existing: Optional[VaultFileDB],
    ):
        """同步研究素材文件到 research_nodes 表"""
        # 從文件名推斷 node_type
        dir_name = os.path.basename(entry.relative_path)
        parent_dir = os.path.dirname(entry.relative_path).split(os.sep)[-1] if os.path.dirname(entry.relative_path) else ""
        node_type = "reference"  # 默認
        for keyword in ["靈感", "inspiration"]:
            if keyword in parent_dir:
                node_type = "inspiration"
                break
        for keyword in ["假設", "hypothesis"]:
            if keyword in parent_dir:
                node_type = "hypothesis"
                break
        for keyword in ["概念", "concept"]:
            if keyword in parent_dir:
                node_type = "concept"
                break

        # 從 metadata 推斷
        if entry.metadata:
            if entry.metadata.get("node_type"):
                node_type = entry.metadata["node_type"]
            title = entry.metadata.get("name") or entry.metadata.get("title") or os.path.splitext(dir_name)[0]
            content = entry.content or ""
        else:
            title = os.path.splitext(dir_name)[0]
            content = entry.content or ""

        if existing and existing.content_hash == content_hash:
            # 內容未變， 不同步
            return

        # 查找或創建 ResearchNodeDB
        research_node = None
        if existing and existing.node_id:
            research_node = db.query(ResearchNodeDB).filter_by(id=existing.node_id).first()

        if not research_node:
            # 新建
            node_id = f"rn_{uuid.uuid4().hex[:12]}"
            research_node = ResearchNodeDB(
                id=node_id,
                project_id=project_id,
                source_file=None,  # 先不關聯 vault file，稍後 upupsert 時設置
                title=title,
                content=content[:2000],  # 戀取前 2000 字
                node_type=node_type,
                status="raw",
            )
            db.add(research_node)
            db.flush()  # flush 以獲取正確的 id

            # 更新 VaultFileDB
            self._upsert_vault_record(
                db, project_id, entry, "research", content_hash,
                sync_status="synced",
                node_id=research_node.id,
            )
            # 更新 research_status
            vault_record = db.query(VaultFileDB).filter_by(
                project_id=project_id, relative_path=entry.relative_path,
            ).first()
            if vault_record:
                vault_record.research_status = "raw"
                db.flush()
        else:
            # 更新
            research_node.title = title
            research_node.content = content[:2000]
            research_node.updated_at = datetime.utcnow()
            self._upsert_vault_record(
                db, project_id, entry, "research", content_hash,
                sync_status="synced",
                node_id=research_node.id,
            )

        logger.info(f"Synced research file: {entry.relative_path} (type={node_type})")
