"""TrajectoryModel — 情緒軌跡數據模型"""

from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class EmotionNode:
    """用戶設定的情緒節點"""
    chapter_index: int
    emotion: str          # neutral / curiosity / dislocation / suspension / recognition / afterglow
    intensity: float = 0.5  # 0.0 ~ 1.0
    note: Optional[str] = None


@dataclass
class EmotionalGuidance:
    """插值後的完整情緒指引（每章一條）"""
    chapter_index: int
    emotion: str
    intensity: float
    fugue_stage: str      # motif_A / variation_A1 / contrast_B / distortion / return_A / dissolve
    note: Optional[str] = None
