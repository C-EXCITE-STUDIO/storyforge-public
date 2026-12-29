"""意識投影 Agent：心理學棱鏡敘事架構核心

ConsciousnessAgent — 主角的意識源（白光）
ProjectionAgent — 主角的意識在宿主體內的折射（光譜中的一種顏色）

設計文件：~/.gstack/projects/StoryForge/seaneo-master-design-20260406-220000.md
"""

import json
from typing import Dict, List, Optional
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm
from .character import CharacterAgent

logger = get_logger('storyforge.agents.consciousness')


class ConsciousnessAgent:
    """意識源 Agent：主角的核心意識

    主角不是角色，是意識源。她的 ghost_wound 和 core_lie 是「源頭級」的，
    化身（ProjectionAgent）繼承並折射它們。
    """

    def __init__(self, name: str, source_profile: dict):
        # 源頭級 P0（不隨化身改變）
        self.name = name
        self.ghost_wound = source_profile.get("ghost_wound", "")
        self.core_lie = source_profile.get("core_lie", "")
        self.external_want = source_profile.get("external_want", source_profile.get("core_desire", ""))
        self.internal_need = source_profile.get("internal_need", "")
        self.arc_type = source_profile.get("arc_type", "POSITIVE_CHANGE")

        # 意識特有狀態
        self.lucidity = 0.0  # 0.0=尚未經歷任何化身 → 1.0=通透
        self.accumulated_fragments: List[dict] = []  # 記憶碎片
        self.spectrum: Dict[str, float] = {}  # {折射軸: 探索深度}
        self.perceptions: List[dict] = []  # 主觀感知矩陣（每個宿主的感知記錄）
        self.current_layer = 0  # 0=初瀾, 1=折映, 2=溺夢, 3=通透

    def create_projection(self, host_profile: dict, refraction_axis: str) -> 'ProjectionAgent':
        """從意識源折射出一個投影"""
        return ProjectionAgent(self, host_profile, refraction_axis)

    def absorb_fragment(self, fragment: dict):
        """吸收一次化身帶回的記憶碎片"""
        if not fragment:
            return
        self.accumulated_fragments.append(fragment)
        axis = fragment.get("refraction_axis", "")
        if axis:
            self.spectrum[axis] = self.spectrum.get(axis, 0.0) + fragment.get("depth", 0.1)

    def advance_layer(self) -> int:
        """推進到下一個時空層級"""
        self.current_layer = min(self.current_layer + 1, 3)
        self.lucidity = self.current_layer / 3.0
        logger.info(f"[ConsciousnessAgent] {self.name} 推進到第 {self.current_layer} 層, lucidity={self.lucidity:.2f}")
        return self.current_layer

    def to_dict(self) -> dict:
        """序列化為 dict（用於 DB 存儲）"""
        return {
            "name": self.name,
            "ghost_wound": self.ghost_wound,
            "core_lie": self.core_lie,
            "external_want": self.external_want,
            "internal_need": self.internal_need,
            "arc_type": self.arc_type,
            "lucidity": self.lucidity,
            "accumulated_fragments": self.accumulated_fragments,
            "spectrum": self.spectrum,
            "perceptions": self.perceptions,
            "current_layer": self.current_layer,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'ConsciousnessAgent':
        """從 dict 恢復（用於 DB 載入）"""
        source_profile = {
            "ghost_wound": data.get("ghost_wound", ""),
            "core_lie": data.get("core_lie", ""),
            "external_want": data.get("external_want", ""),
            "internal_need": data.get("internal_need", ""),
            "arc_type": data.get("arc_type", "POSITIVE_CHANGE"),
        }
        agent = cls(name=data.get("name", "主角"), source_profile=source_profile)
        agent.lucidity = data.get("lucidity", 0.0)
        agent.accumulated_fragments = data.get("accumulated_fragments", [])
        agent.spectrum = data.get("spectrum", {})
        agent.current_layer = data.get("current_layer", 0)
        agent.perceptions = data.get("perceptions", [])
        return agent


class ProjectionAgent(CharacterAgent):
    """投影 Agent：主角的意識在宿主體內的折射

    繼承 CharacterAgent 所有欄位（P0 + P1），確保與引擎完整兼容。
    通過覆寫 _subconscious_scan 注入主角的意識滲透，創造「我式文體」效果。
    """

    def __init__(self, consciousness: ConsciousnessAgent,
                 host_profile: dict, refraction_axis: str):
        # 顯式構建完整的 bgm_profile，確保 CharacterAgent 所有欄位都初始化
        full_profile = {
            "name": host_profile.get("name", "?"),
            "identity": host_profile.get("identity", ""),
            "archetype": host_profile.get("archetype", "旅人"),
            "core_desire": host_profile.get("core_desire", ""),
            "core_fear": host_profile.get("core_fear", ""),
            "beliefs": host_profile.get("beliefs", []),
            "long_term_goal": host_profile.get("long_term_goal", ""),
            "current_motive": host_profile.get("current_motive", ""),
            "status": host_profile.get("status", "正常"),
            "traits": host_profile.get("traits", []),
            # P0 因果鏈
            "ghost_wound": host_profile.get("ghost_wound", ""),
            "core_lie": host_profile.get("core_lie", ""),
            "external_want": host_profile.get("external_want", ""),
            "internal_need": host_profile.get("internal_need", ""),
            "arc_type": host_profile.get("arc_type", "POSITIVE_CHANGE"),
            "would_never": host_profile.get("would_never", []),
            "would_always": host_profile.get("would_always", []),
            # P1 聲音
            "enneagram_type": host_profile.get("enneagram_type"),
            "vocabulary_level": host_profile.get("vocabulary_level", ""),
            "sentence_style": host_profile.get("sentence_style", ""),
            "perception_focus": host_profile.get("perception_focus", ""),
        }
        super().__init__(full_profile["name"], full_profile)

        # 意識源引用
        self.consciousness = consciousness
        self.refraction_axis = refraction_axis

        # P0 blend：主角的源頭 × 宿主環境（覆蓋 super() 初始化的值）
        self._blend_p0(host_profile)

        # 意識滲透控制
        self.memory_leak = consciousness.lucidity  # lucidity 越高，主角的記憶滲透越多
        self.host_identity_intact = True  # 宿主人格是否完好

        logger.info(
            f"[ProjectionAgent] 創建投影：宿主={self.name}, "
            f"折射軸={refraction_axis}, memory_leak={self.memory_leak:.2f}"
        )

    def _blend_p0(self, host_profile: dict):
        """將主角的源頭 P0 與宿主的環境融合

        P0 blend 邏輯：
        - ghost_wound: 宿主有自己的就用宿主的，否則繼承主角的
        - core_lie: 宿主有自己的就用宿主的，否則通過折射軸變形主角的
        - internal_need: 始終保持主角的源頭需求
        """
        # ghost_wound: 主角的核心創傷在宿主環境中的具體化
        host_wound = host_profile.get("ghost_wound", "")
        self.ghost_wound = host_wound or self.consciousness.ghost_wound

        # core_lie: 主角的核心謊言通過折射軸變形
        host_lie = host_profile.get("core_lie", "")
        if host_lie:
            self.core_lie = host_lie
        else:
            # Phase 1: 直接返回源頭謊言，LLM 折射在 Phase 2 實現
            self.core_lie = self.consciousness.core_lie

        # internal_need 保持主角的源頭需求
        self.internal_need = self.consciousness.internal_need

        # external_want 保持主角的源頭渴望
        self.external_want = self.consciousness.external_want

    async def _subconscious_scan(self, world_context: str) -> str:
        """覆寫：注入主角的意識滲透，創造「我式文體」效果

        先調用父類的潛意識掃描（宿主自己的聲音），
        再疊加主角的記憶碎片，使敘事產生「視角滑動」。
        """
        # 宿主自己的潛意識
        host_scan = await super()._subconscious_scan(world_context)

        # 疊加主角的意識滲透
        if self.consciousness and self.consciousness.accumulated_fragments:
            recent = self.consciousness.accumulated_fragments[-3:]
            recent_summaries = []
            for f in recent:
                summary = f.get("memory", f.get("refraction_axis", "…"))
                recent_summaries.append(str(summary)[:80])
            overlay = f"\n【意識滲透】你的記憶中有不屬於這具身體的碎片：{recent_summaries}"
            host_scan += overlay

        return host_scan

    def to_dict(self) -> dict:
        """序列化投影狀態（用於 DB 存儲）"""
        return {
            "name": self.name,
            "refraction_axis": self.refraction_axis,
            "memory_leak": self.memory_leak,
            "host_identity_intact": self.host_identity_intact,
            "ghost_wound": self.ghost_wound,
            "core_lie": self.core_lie,
            "internal_need": self.internal_need,
            "status": self.status,
            "current_motive": self.current_motive,
        }
