"""
ResearchEngine — 研究推演引擎主入口

Phase 1: 調度 InspirationIncubator
Phase 2: + HypothesisValidator
Phase 3: + SettingDeductionEngine + SmartCommit
"""

from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..models.database import ResearchNodeDB, ResearchEdgeDB
from .research.incubator import InspirationIncubator
from ..utils.logger import get_logger

logger = get_logger('storyforge.research_engine')


class ResearchEngine:
    """研究推演引擎主入口"""

    def __init__(self):
        self.incubator = InspirationIncubator()

    # ────────── 分析 ──────────

    async def analyze(
        self,
        db: Session,
        project_id: str,
        file_paths: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """觸發靈感孵化分析"""
        return await self.incubator.analyze(db, project_id, file_paths)

    # ────────── 查詢 ──────────

    def get_nodes(
        self,
        db: Session,
        project_id: str,
        page: int = 1,
        page_size: int = 50,
        status: Optional[str] = None,
        node_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """列出研究節點（分頁）"""
        query = db.query(ResearchNodeDB).filter_by(project_id=project_id)

        if status:
            query = query.filter(ResearchNodeDB.status == status)
        if node_type:
            query = query.filter(ResearchNodeDB.node_type == node_type)

        total = query.count()
        nodes = query.order_by(
            ResearchNodeDB.updated_at.desc()
        ).offset((page - 1) * page_size).limit(page_size).all()

        return {
            "nodes": [
                {
                    "id": n.id,
                    "title": n.title,
                    "node_type": n.node_type,
                    "status": n.status,
                    "source_file": n.source_file,
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                    "updated_at": n.updated_at.isoformat() if n.updated_at else None,
                }
                for n in nodes
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def get_node(self, db: Session, node_id: str) -> Optional[Dict[str, Any]]:
        """取得單一研究節點詳情"""
        node = db.query(ResearchNodeDB).filter_by(id=node_id).first()
        if not node:
            return None

        # 取得相關 edges
        edges = db.query(ResearchEdgeDB).filter(
            (ResearchEdgeDB.source_id == node_id) |
            (ResearchEdgeDB.target_id == node_id)
        ).all()

        return {
            "node": {
                "id": node.id,
                "project_id": node.project_id,
                "title": node.title,
                "content": node.content,
                "node_type": node.node_type,
                "status": node.status,
                "source_file": node.source_file,
                "attributes": node.attributes,
                "created_at": node.created_at.isoformat() if node.created_at else None,
                "updated_at": node.updated_at.isoformat() if node.updated_at else None,
            },
            "edges": [
                {
                    "id": e.id,
                    "source_id": e.source_id,
                    "target_id": e.target_id,
                    "relation_type": e.relation_type,
                    "strength": e.strength,
                    "evidence": e.evidence,
                }
                for e in edges
            ],
        }

    def get_edges(
        self,
        db: Session,
        project_id: str,
        node_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """取得研究邊（可選按 node_id 過濾）"""
        query = db.query(ResearchEdgeDB).filter_by(project_id=project_id)

        if node_id:
            query = query.filter(
                (ResearchEdgeDB.source_id == node_id) |
                (ResearchEdgeDB.target_id == node_id)
            )

        edges = query.all()

        return [
            {
                "id": e.id,
                "source_id": e.source_id,
                "target_id": e.target_id,
                "relation_type": e.relation_type,
                "strength": e.strength,
                "evidence": e.evidence,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in edges
        ]
