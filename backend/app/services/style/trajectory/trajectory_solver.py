"""TrajectorySolver — 線性插值 + fugue_stage 映射

算法：
1. 用戶設定 N 個節點（chapter_index, emotion, intensity）
2. 對未設定的章節，線性插值 intensity
3. 情緒（emotion）取最近已設定節點的值
4. fugue_stage 根據章節在整體中的位置映射到 6 階段
"""

from typing import List, Optional

from .trajectory_model import EmotionNode, EmotionalGuidance

# 6 階段賦格結構
FUGUE_STAGES = ["motif_A", "variation_A1", "contrast_B", "distortion", "return_A", "dissolve"]

# 6 情緒序列
EMOTION_SEQUENCE = ["neutral", "curiosity", "dislocation", "suspension", "recognition", "afterglow"]


def solve_trajectory(
    nodes: List[EmotionNode],
    total_chapters: int,
) -> List[EmotionalGuidance]:
    """根據用戶設定的節點，插值生成完整情緒軌跡

    Args:
        nodes: 用戶設定的情緒節點（按 chapter_index 排序）
        total_chapters: 總章節數

    Returns:
        每章一條 EmotionalGuidance
    """
    if total_chapters <= 0:
        return []

    # 0 個節點：全部 neutral
    if not nodes:
        return [
            EmotionalGuidance(
                chapter_index=i,
                emotion="neutral",
                intensity=0.3,
                fugue_stage=_map_fugue_stage(i, total_chapters),
            )
            for i in range(total_chapters)
        ]

    # 排序
    sorted_nodes = sorted(nodes, key=lambda n: n.chapter_index)

    # 建立插值索引
    node_map = {n.chapter_index: n for n in sorted_nodes}

    result = []
    for i in range(total_chapters):
        if i in node_map:
            # 用戶明確設定的章節
            node = node_map[i]
            result.append(EmotionalGuidance(
                chapter_index=i,
                emotion=node.emotion,
                intensity=node.intensity,
                fugue_stage=_map_fugue_stage(i, total_chapters),
                note=node.note,
            ))
        else:
            # 插值章節
            intensity = _interpolate_intensity(i, sorted_nodes)
            emotion = _nearest_emotion(i, sorted_nodes)
            result.append(EmotionalGuidance(
                chapter_index=i,
                emotion=emotion,
                intensity=intensity,
                fugue_stage=_map_fugue_stage(i, total_chapters),
            ))

    return result


def _interpolate_intensity(chapter: int, nodes: List[EmotionNode]) -> float:
    """線性插值 intensity"""
    # 找前後最近的已設定節點
    before = None
    after = None
    for n in nodes:
        if n.chapter_index <= chapter:
            before = n
        if n.chapter_index >= chapter and after is None:
            after = n

    # 都在前面或都在後面，取最近的
    if before is None and after is not None:
        return after.intensity
    if after is None and before is not None:
        return before.intensity
    if before is None and after is None:
        return 0.3

    # 剛好是同一個節點
    if before.chapter_index == after.chapter_index:
        return before.intensity

    # 線性插值
    span = after.chapter_index - before.chapter_index
    if span == 0:
        return before.intensity
    t = (chapter - before.chapter_index) / span
    return before.intensity + t * (after.intensity - before.intensity)


def _nearest_emotion(chapter: int, nodes: List[EmotionNode]) -> str:
    """取最近已設定節點的 emotion"""
    nearest = min(nodes, key=lambda n: abs(n.chapter_index - chapter))
    return nearest.emotion


def _map_fugue_stage(chapter_index: int, total_chapters: int) -> str:
    """根據章節在整體中的比例位置映射到 6 階段"""
    if total_chapters <= 1:
        return FUGUE_STAGES[0]

    # 等分映射
    ratio = chapter_index / (total_chapters - 1) if total_chapters > 1 else 0
    stage_index = min(int(ratio * len(FUGUE_STAGES)), len(FUGUE_STAGES) - 1)
    return FUGUE_STAGES[stage_index]
