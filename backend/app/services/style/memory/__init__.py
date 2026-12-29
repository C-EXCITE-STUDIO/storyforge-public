"""MotifMemory — 跨章節主題記憶系統（V5）

提供 Motif 的創建、查詢、變奏和消解功能。
持久化到 SQLAlchemy ORM（MotifDB）。
"""

from .motif_store import MotifMemory
from .variation_engine import suggest_variation

__all__ = ["MotifMemory", "suggest_variation"]
