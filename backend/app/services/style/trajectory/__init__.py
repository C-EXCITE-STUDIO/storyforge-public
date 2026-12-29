"""EmotionalTrajectory — 情緒軌跡系統（V5）

根據用戶設定的情緒節點，插值生成完整的情緒軌跡指引。
"""
from .trajectory_model import EmotionalGuidance, EmotionNode
from .trajectory_solver import solve_trajectory

__all__ = ["EmotionalGuidance", "EmotionNode", "solve_trajectory"]
