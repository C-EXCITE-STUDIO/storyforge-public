"""MotifStore — SQLAlchemy ORM 持久化層

Motif 生命週期：
  create → active → (variation → active) → dissolve
"""

import uuid
import logging
from typing import Optional, List

from sqlalchemy.orm import Session

from ....models.database import MotifDB, SessionLocal

logger = logging.getLogger(__name__)


def _gen_id() -> str:
    return f"motif_{uuid.uuid4().hex[:12]}"


class MotifMemory:
    """跨章節 Motif 記憶管理器

    用法：
        mem = MotifMemory()
        mem.create(project_id, chapter_index=1, motif_type="image", content="月光映在牆上")
        motifs = mem.get_active(project_id, chapter_index=3)
    """

    def __init__(self, session: Optional[Session] = None):
        self._session = session

    def _get_session(self) -> Session:
        if self._session:
            return self._session
        return SessionLocal()

    def create(
        self,
        project_id: str,
        chapter_index: int,
        motif_type: str,
        content: str,
        emotional_tag: Optional[str] = None,
        strength: float = 0.5,
    ) -> MotifDB:
        """創建一個新的 Motif"""
        session = self._get_session()
        motif = MotifDB(
            id=_gen_id(),
            project_id=project_id,
            chapter_index=chapter_index,
            motif_type=motif_type,
            content=content,
            emotional_tag=emotional_tag,
            strength=strength,
            status="active",
        )
        session.add(motif)
        session.commit()
        session.refresh(motif)
        logger.info("Motif created: %s (%s) ch=%d", motif.id, motif_type, chapter_index)
        return motif

    def get_active(self, project_id: str, chapter_index: int) -> List[MotifDB]:
        """查詢到指定章節為止仍活躍的 motifs（未消解）"""
        session = self._get_session()
        return (
            session.query(MotifDB)
            .filter(
                MotifDB.project_id == project_id,
                MotifDB.chapter_index <= chapter_index,
                MotifDB.status == "active",
            )
            .order_by(MotifDB.chapter_index, MotifDB.created_at)
            .all()
        )

    def get_by_project(self, project_id: str) -> List[MotifDB]:
        """查詢專案所有 motifs"""
        session = self._get_session()
        return (
            session.query(MotifDB)
            .filter(MotifDB.project_id == project_id)
            .order_by(MotifDB.chapter_index)
            .all()
        )

    def dissolve(self, motif_id: str) -> bool:
        """標記 motif 為已消解"""
        session = self._get_session()
        motif = session.query(MotifDB).filter(MotifDB.id == motif_id).first()
        if not motif:
            return False
        motif.status = "dissolved"
        session.commit()
        logger.info("Motif dissolved: %s", motif_id)
        return True

    def link_variation(self, source_id: str, target_id: str) -> bool:
        """標記 target motif 是 source 的變奏"""
        session = self._get_session()
        target = session.query(MotifDB).filter(MotifDB.id == target_id).first()
        if not target:
            return False
        target.source_motif_id = source_id
        session.commit()
        return True

    def delete(self, motif_id: str) -> bool:
        """永久刪除 motif"""
        session = self._get_session()
        motif = session.query(MotifDB).filter(MotifDB.id == motif_id).first()
        if not motif:
            return False
        session.delete(motif)
        session.commit()
        return True

    def to_prompt_text(self, motifs: List[MotifDB]) -> str:
        """將 motif 列表轉為可注入 prompt 的文本"""
        if not motifs:
            return ""
        lines = []
        for m in motifs:
            tag = f"[{m.emotional_tag}]" if m.emotional_tag else ""
            lines.append(f"- ({m.motif_type}) {m.content} {tag}")
        return "\n".join(lines)
