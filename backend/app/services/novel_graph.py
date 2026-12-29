"""
NovelGraph — SQLite 知識圖譜 + LLM NER 服務

本地 SQLite 圖譜後端。
所有方法接受 db: Session 參數，由調用方管理事務邊界。
"""

import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy.orm import Session

from ..models.database import (
    GraphNodeDB, GraphEdgeDB, GraphEventDB, ChapterDB,
)
from ..utils.logger import get_logger

logger = get_logger('storyforge.novel_graph')


class NovelGraph:
    """SQLite 知識圖譜服務"""

    # ────────── Node CRUD ──────────

    def add_node(
        self, db: Session, project_id: str, name: str, entity_type: str,
        description: str = "", attributes: Optional[Dict] = None,
        first_seen_chapter: Optional[int] = None,
        confidence: float = 1.0,
    ) -> GraphNodeDB:
        node = GraphNodeDB(
            id=f"gn_{uuid.uuid4().hex[:12]}",
            project_id=project_id,
            name=name,
            type=entity_type,
            description=description,
            attributes_json=json.dumps(attributes, ensure_ascii=False) if attributes else None,
            first_seen_chapter=first_seen_chapter,
            last_seen_chapter=first_seen_chapter,
            confidence=confidence,
        )
        db.add(node)
        db.flush()
        return node

    def get_node(self, db: Session, node_id: str) -> Optional[GraphNodeDB]:
        return db.query(GraphNodeDB).filter_by(id=node_id, is_deleted=False).first()

    def find_node_by_name(
        self, db: Session, project_id: str, name: str, entity_type: Optional[str] = None,
    ) -> Optional[GraphNodeDB]:
        q = db.query(GraphNodeDB).filter_by(
            project_id=project_id, name=name, is_deleted=False,
        )
        if entity_type:
            q = q.filter_by(type=entity_type)
        return q.first()

    def update_node(self, db: Session, node_id: str, **kwargs) -> Optional[GraphNodeDB]:
        node = db.query(GraphNodeDB).filter_by(id=node_id).first()
        if not node:
            return None
        for k, v in kwargs.items():
            if k == 'attributes' and isinstance(v, dict):
                v = json.dumps(v, ensure_ascii=False)
                k = 'attributes_json'
            if hasattr(node, k):
                setattr(node, k, v)
        node.updated_at = datetime.utcnow()
        db.flush()
        return node

    def soft_delete_node(self, db: Session, node_id: str) -> Optional[GraphNodeDB]:
        return self.update_node(db, node_id, is_deleted=True)

    def list_nodes(
        self, db: Session, project_id: str, entity_type: Optional[str] = None,
        include_deleted: bool = False,
    ) -> List[GraphNodeDB]:
        q = db.query(GraphNodeDB).filter_by(project_id=project_id)
        if not include_deleted:
            q = q.filter_by(is_deleted=False)
        if entity_type:
            q = q.filter_by(type=entity_type)
        return q.order_by(GraphNodeDB.created_at).all()

    # ────────── Edge CRUD ──────────

    def add_edge(
        self, db: Session, project_id: str, source_node_id: str, target_node_id: str,
        relationship_type: str, description: str = "",
        first_seen_chapter: Optional[int] = None,
        confidence: float = 1.0,
    ) -> GraphEdgeDB:
        edge = GraphEdgeDB(
            id=f"ge_{uuid.uuid4().hex[:12]}",
            project_id=project_id,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            relationship_type=relationship_type,
            description=description,
            first_seen_chapter=first_seen_chapter,
            last_seen_chapter=first_seen_chapter,
            confidence=confidence,
        )
        db.add(edge)
        db.flush()
        return edge

    def get_edge(self, db: Session, edge_id: str) -> Optional[GraphEdgeDB]:
        return db.query(GraphEdgeDB).filter_by(id=edge_id, is_deleted=False).first()

    def find_edge(
        self, db: Session, project_id: str, source_node_id: str,
        target_node_id: str, relationship_type: str,
    ) -> Optional[GraphEdgeDB]:
        return db.query(GraphEdgeDB).filter_by(
            project_id=project_id,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            relationship_type=relationship_type,
            is_deleted=False,
        ).first()

    def update_edge(self, db: Session, edge_id: str, **kwargs) -> Optional[GraphEdgeDB]:
        edge = db.query(GraphEdgeDB).filter_by(id=edge_id).first()
        if not edge:
            return None
        for k, v in kwargs.items():
            if hasattr(edge, k):
                setattr(edge, k, v)
        edge.updated_at = datetime.utcnow()
        db.flush()
        return edge

    def list_edges(
        self, db: Session, project_id: str, relationship_type: Optional[str] = None,
        include_deleted: bool = False,
    ) -> List[GraphEdgeDB]:
        q = db.query(GraphEdgeDB).filter_by(project_id=project_id)
        if not include_deleted:
            q = q.filter_by(is_deleted=False)
        if relationship_type:
            q = q.filter_by(relationship_type=relationship_type)
        return q.order_by(GraphEdgeDB.created_at).all()

    # ────────── Event logging ──────────

    def log_event(
        self, db: Session, project_id: str, chapter_num: Optional[int],
        event_type: str, entity_type: str, entity_id: str,
        delta: Optional[Dict] = None,
    ):
        evt = GraphEventDB(
            project_id=project_id,
            chapter_num=chapter_num,
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            delta_json=json.dumps(delta, ensure_ascii=False) if delta else None,
        )
        db.add(evt)
        db.flush()

    # ────────── Bulk: apply NER result ──────────

    def apply_ner_result(
        self, db: Session, project_id: str, chapter_num: int, ner_result: Dict,
    ) -> Dict[str, int]:
        """批量應用 NER 結果到圖譜。返回計數統計。"""
        stats = {"nodes_added": 0, "nodes_updated": 0, "edges_added": 0}

        # 1. 處理新實體
        for ent in ner_result.get("new_entities", []):
            name = ent.get("name", "").strip()
            etype = ent.get("type", "").strip()
            if not name or not etype:
                continue

            existing = self.find_node_by_name(db, project_id, name, etype)
            if existing:
                # 已存在同名同類型實體，跳過（可能是 NER 重複提取）
                continue

            node = self.add_node(
                db, project_id, name, etype,
                description=ent.get("description", ""),
                attributes=ent.get("attributes"),
                first_seen_chapter=chapter_num,
                confidence=ent.get("confidence", 1.0),
            )
            self.log_event(
                db, project_id, chapter_num, "ADD", "node", node.id,
                delta={"name": name, "type": etype},
            )
            stats["nodes_added"] += 1

        # 2. 處理實體更新
        for upd in ner_result.get("updated_entities", []):
            name = upd.get("name", "").strip()
            if not name:
                continue

            existing = self.find_node_by_name(db, project_id, name)
            if not existing:
                continue

            new_info = upd.get("new_info", "")
            if new_info:
                desc = (existing.description or "") + "\n" + new_info
                self.update_node(db, existing.id, description=desc, last_seen_chapter=chapter_num)
                self.log_event(
                    db, project_id, chapter_num, "UPDATE", "node", existing.id,
                    delta={"new_info": new_info},
                )
                stats["nodes_updated"] += 1

        # 3. 處理新關係
        for rel in ner_result.get("new_relationships", []):
            source_name = rel.get("source", "").strip()
            target_name = rel.get("target", "").strip()
            rel_type = rel.get("type", "").strip()
            if not source_name or not target_name or not rel_type:
                continue

            source_node = self.find_node_by_name(db, project_id, source_name)
            target_node = self.find_node_by_name(db, project_id, target_name)
            if not source_node or not target_node:
                logger.debug(f"跳過關係，找不到節點: {source_name} → {target_name}")
                continue

            existing_edge = self.find_edge(
                db, project_id, source_node.id, target_node.id, rel_type,
            )
            if existing_edge:
                self.update_edge(db, existing_edge.id, last_seen_chapter=chapter_num)
                self.log_event(
                    db, project_id, chapter_num, "UPDATE", "edge", existing_edge.id,
                )
                continue

            edge = self.add_edge(
                db, project_id, source_node.id, target_node.id, rel_type,
                description=rel.get("description", ""),
                first_seen_chapter=chapter_num,
            )
            self.log_event(
                db, project_id, chapter_num, "ADD", "edge", edge.id,
                delta={"source": source_name, "target": target_name, "type": rel_type},
            )
            stats["edges_added"] += 1

        logger.info(
            f"[NER apply] project={project_id} ch={chapter_num}: "
            f"+{stats['nodes_added']} nodes, ~{stats['nodes_updated']} updated, "
            f"+{stats['edges_added']} edges"
        )
        return stats

    # ────────── Snapshot & Diff ──────────

    def get_graph_snapshot(
        self, db: Session, project_id: str, up_to_chapter: Optional[int] = None,
    ) -> Dict[str, Any]:
        """獲取圖譜快照（可選擇截至某章節）。"""
        nodes_q = db.query(GraphNodeDB).filter_by(project_id=project_id, is_deleted=False)
        edges_q = db.query(GraphEdgeDB).filter_by(project_id=project_id, is_deleted=False)

        if up_to_chapter is not None:
            nodes_q = nodes_q.filter(GraphNodeDB.first_seen_chapter <= up_to_chapter)
            edges_q = edges_q.filter(GraphEdgeDB.first_seen_chapter <= up_to_chapter)

        nodes = nodes_q.order_by(GraphNodeDB.created_at).all()
        edges = edges_q.order_by(GraphEdgeDB.created_at).all()

        def _node_to_dict(n: GraphNodeDB) -> Dict:
            attrs = {}
            if n.attributes_json:
                try:
                    attrs = json.loads(n.attributes_json)
                except (json.JSONDecodeError, TypeError):
                    pass
            return {
                "id": n.id, "name": n.name, "type": n.type,
                "description": n.description or "",
                "attributes": attrs,
                "first_seen_chapter": n.first_seen_chapter,
                "last_seen_chapter": n.last_seen_chapter,
                "confidence": n.confidence,
            }

        def _edge_to_dict(e: GraphEdgeDB) -> Dict:
            return {
                "id": e.id,
                "source_node_id": e.source_node_id,
                "target_node_id": e.target_node_id,
                "relationship_type": e.relationship_type,
                "description": e.description or "",
                "first_seen_chapter": e.first_seen_chapter,
                "last_seen_chapter": e.last_seen_chapter,
                "confidence": e.confidence,
            }

        return {
            "nodes": [_node_to_dict(n) for n in nodes],
            "edges": [_edge_to_dict(e) for e in edges],
            "node_count": len(nodes),
            "edge_count": len(edges),
        }

    def diff_chapters(
        self, db: Session, project_id: str, from_chapter: int, to_chapter: int,
    ) -> Dict[str, Any]:
        """比較兩個章節之間的圖譜差異。"""
        snapshot_before = self.get_graph_snapshot(db, project_id, up_to_chapter=from_chapter)
        snapshot_after = self.get_graph_snapshot(db, project_id, up_to_chapter=to_chapter)

        before_ids = {n["id"] for n in snapshot_before["nodes"]}
        after_ids = {n["id"] for n in snapshot_after["nodes"]}
        before_edge_ids = {e["id"] for e in snapshot_before["edges"]}
        after_edge_ids = {e["id"] for e in snapshot_after["edges"]}

        added_nodes = [n for n in snapshot_after["nodes"] if n["id"] not in before_ids]
        removed_nodes = [n for n in snapshot_before["nodes"] if n["id"] not in after_ids]
        added_edges = [e for e in snapshot_after["edges"] if e["id"] not in before_edge_ids]
        removed_edges = [e for e in snapshot_before["edges"] if e["id"] not in after_edge_ids]

        return {
            "from_chapter": from_chapter,
            "to_chapter": to_chapter,
            "added_nodes": added_nodes,
            "removed_nodes": removed_nodes,
            "added_edges": added_edges,
            "removed_edges": removed_edges,
            "stats": {
                "added_nodes": len(added_nodes),
                "removed_nodes": len(removed_nodes),
                "added_edges": len(added_edges),
                "removed_edges": len(removed_edges),
            },
        }
