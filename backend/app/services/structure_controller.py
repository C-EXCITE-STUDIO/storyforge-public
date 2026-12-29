"""
敘事結構控制器 (Narrative Structure Controller)
===============================================
確定性的敘事結構狀態機，管理 NESTED_SYMMETRIC 等需要精確控制
堆疊/回收順序的結構類型。

職責：
  - 初始化堆疊狀態
  - 確定性地返回下一個應推進的時間線
  - 回收階段注入「呼應前半段」的結構性指令
  - 不涉及 LLM 調用，純邏輯

支持的結構類型：
  - NESTED_SYMMETRIC: A→B→C…→F→…→C→B→A（雲圖式）
  - 未來可擴展：RING, SPIRAL 等
"""
import copy
from typing import Optional, Tuple, List
from ..utils.logger import get_logger

logger = get_logger('storyforge.structure')


class StructureController:
    """確定性敘事結構控制器"""

    # =================== NESTED_SYMMETRIC ===================

    @staticmethod
    def init_nested_symmetric(storyline_ids: list, storyline_titles: list,
                               rounds_per_segment: int = 3) -> dict:
        """
        初始化巢狀對稱結構的堆疊狀態。

        雲圖式結構：A→B→C→D→E→F→E'→D'→C'→B'→A'
        - 前半段（stacking）：建立每條線的開端，層層深入
        - 中心點（midpoint）：最內層的故事完整展開
        - 後半段（unwinding）：逆序回收每條線，呼應前半段的伏筆

        Args:
            storyline_ids: 時間線 ID 列表（按堆疊順序）
            storyline_titles: 時間線標題列表（與 IDs 一一對應）
            rounds_per_segment: 每個 segment 推演的輪次數

        Returns:
            結構狀態 dict，存入 SimulationSessionDB.structure_state
        """
        n = len(storyline_ids)
        if n == 0:
            return {"phase": "completed", "full_sequence": [], "pointer": 0}

        # 正向堆疊：A→B→C→D→E→F
        # 反向回收：E'→D'→C'→B'→A'（跳過中心點 F，因為 F 只出現一次作為完整展開）
        full_sequence = list(storyline_ids) + list(reversed(storyline_ids[:-1]))

        title_map = dict(zip(storyline_ids, storyline_titles))

        return {
            "structure_type": "NESTED_SYMMETRIC",
            "stack": list(storyline_ids),
            "full_sequence": full_sequence,
            "phase": "stacking",
            "pointer": 0,
            "midpoint": n - 1,                   # F 是中轉點（index = n-1）
            "total_segments": len(full_sequence),
            "rounds_per_segment": rounds_per_segment,
            "current_segment_round": 0,           # 當前 segment 內已推演的輪次
            "title_map": title_map,
        }

    @staticmethod
    def get_next_storyline(state: dict) -> Tuple[Optional[str], str, dict]:
        """
        根據當前堆疊狀態，返回下一個應推進的時間線。

        Returns:
            (storyline_id, phase, echo_info):
            - storyline_id: 下一個推進的時間線 ID，None 表示結構已完成
            - phase: "stacking" / "midpoint" / "unwinding" / "completed"
            - echo_info: 回收階段的呼應指令
        """
        if not state or state.get("phase") == "completed":
            return None, "completed", {}

        seq = state.get("full_sequence", [])
        ptr = state.get("pointer", 0)
        midpoint = state.get("midpoint", 0)
        title_map = state.get("title_map", {})

        if ptr >= len(seq):
            return None, "completed", {}

        sl_id = seq[ptr]

        if ptr < midpoint:
            phase = "stacking"
            echo_info = {
                "structural_position": f"堆疊第 {ptr + 1} 層（共 {midpoint + 1} 層）",
                "directive": (
                    f"這是「{title_map.get(sl_id, sl_id)}」的開端段。"
                    f"應建立核心角色、核心衝突和關鍵伏筆，但故事不要完結——"
                    f"要在一個懸念或中斷點停下，為後半段的回收做準備。"
                ),
            }
        elif ptr == midpoint:
            phase = "midpoint"
            echo_info = {
                "structural_position": f"結構中心點（最內層）",
                "is_center": True,
                "directive": (
                    f"這是巢狀結構的最內層——「{title_map.get(sl_id, sl_id)}」。"
                    f"此段應完整展開故事弧線，是全書的主題核心。"
                    f"所有外層時間線的主題迴響都應在此匯聚。"
                ),
            }
        else:
            phase = "unwinding"
            # 回收階段：找到前半段的對應 segment
            mirror_idx = 2 * midpoint - ptr
            if 0 <= mirror_idx < len(seq):
                echo_sl_id = seq[mirror_idx]
                echo_title = title_map.get(echo_sl_id, echo_sl_id)
            else:
                echo_sl_id = None
                echo_title = "未知"

            unwind_position = ptr - midpoint  # 回收的第幾層
            total_unwind = len(seq) - midpoint - 1

            echo_info = {
                "structural_position": f"回收第 {unwind_position} 層（共 {total_unwind} 層）",
                "echo_storyline_id": echo_sl_id,
                "echo_title": echo_title,
                "directive": (
                    f"本章是「{title_map.get(sl_id, sl_id)}」的回收段，"
                    f"必須呼應和回收前半段（堆疊期）中「{echo_title}」建立的伏筆和主題。\n"
                    f"具體要求：\n"
                    f"1. 解答前半段留下的懸念\n"
                    f"2. 與前半段形成主題鏡像或呼應\n"
                    f"3. 角色應經歷與前半段對稱的命運轉折\n"
                    f"4. 可引用前半段的關鍵意象或物件作為連結"
                ),
            }

        return sl_id, phase, echo_info

    @staticmethod
    def advance(state: dict) -> dict:
        """
        推進堆疊指針。

        在每個 segment 的所有輪次結束後調用。
        如果 segment 內輪次未用完，只推進 segment 內計數。
        """
        state = copy.deepcopy(state)

        segment_round = state.get("current_segment_round", 0) + 1
        rounds_per_seg = state.get("rounds_per_segment", 3)

        if segment_round >= rounds_per_seg:
            # segment 完成，推進到下一個 segment
            state["pointer"] = state.get("pointer", 0) + 1
            state["current_segment_round"] = 0

            midpoint = state.get("midpoint", 0)
            total = len(state.get("full_sequence", []))
            ptr = state["pointer"]

            if ptr > midpoint:
                state["phase"] = "unwinding"
            if ptr >= total:
                state["phase"] = "completed"
        else:
            # segment 內繼續
            state["current_segment_round"] = segment_round

        return state

    @staticmethod
    def should_advance_segment(state: dict) -> bool:
        """檢查當前 segment 是否已用完所有輪次"""
        segment_round = state.get("current_segment_round", 0)
        rounds_per_seg = state.get("rounds_per_segment", 3)
        return segment_round >= rounds_per_seg - 1  # 下一次 advance 會切換

    @staticmethod
    def get_progress(state: dict) -> dict:
        """返回結構進度信息"""
        total = state.get("total_segments", 0)
        ptr = state.get("pointer", 0)
        seg_round = state.get("current_segment_round", 0)
        rounds_per = state.get("rounds_per_segment", 3)

        return {
            "total_segments": total,
            "current_segment": min(ptr + 1, total),
            "segment_round": seg_round + 1,
            "rounds_per_segment": rounds_per,
            "phase": state.get("phase", "unknown"),
            "progress_pct": round(
                (ptr * rounds_per + seg_round) / max((total * rounds_per), 1) * 100, 1
            ),
        }

    # =================== 未來擴展入口 ===================

    @staticmethod
    def init_structure(structure_type: str, storyline_ids: list,
                       storyline_titles: list, **kwargs) -> dict:
        """統一入口：根據結構類型初始化狀態"""
        if structure_type in ("NESTED", "NESTED_SYMMETRIC"):
            return StructureController.init_nested_symmetric(
                storyline_ids, storyline_titles,
                rounds_per_segment=kwargs.get("rounds_per_segment", 3)
            )
        # 未來可擴展其他結構類型
        return {"structure_type": structure_type, "phase": "dynamic"}

    @staticmethod
    def is_deterministic(state: dict) -> bool:
        """判斷當前結構是否使用確定性控制（而非 LLM 動態調度）"""
        return state.get("structure_type") in ("NESTED_SYMMETRIC",)
