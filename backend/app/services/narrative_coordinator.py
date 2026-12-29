import asyncio
import json
from typing import List, Dict, Any, Optional
from ..utils.logger import get_logger
from .agents.director import DirectorAgent
from .agents.narrative import NarrativeAgent
from .agents.character import CharacterAgent
from .agents.world import WorldAgent
from .agents.foreshadowing import ForeshadowingAgent

logger = get_logger('storyforge.services.narrative_coordinator')

class NarrativeCoordinator:
    """協調導演、角色與敘事 Agent 的交互邏輯"""
    def __init__(self, client, char_semaphore: asyncio.Semaphore, style_engine=None):
        self.client = client
        self.director = DirectorAgent()
        self.narrative = NarrativeAgent(style_engine=style_engine)
        self.world = WorldAgent()
        self.foreshadowing = ForeshadowingAgent()
        self.char_semaphore = char_semaphore

    async def get_character_actions(self, 
                                    profiles: List[dict], 
                                    characters: List[CharacterAgent],
                                    scene_cfg: dict, 
                                    current_context: str, 
                                    world_context: str, 
                                    round_num: int) -> List[dict]:
        """並行獲取所有角色的行動決策"""
        async def _get_char_action(p):
            async with self.char_semaphore:
                name = p.get("name", "?")
                matching = [c for c in characters if c.name == name]
                if matching:
                    return await matching[0].decide_action(
                        scene_cfg, current_context,
                        [], # 同步點權變：並行時暫不考慮本輪他人行動
                        world_context,
                        round_num
                    )
                else:
                    return {
                        "character_name": name, 
                        "action_type": "DECISION",
                        "description": f"{name}保持觀望。", 
                        "dialogue": "",
                        "inner_thought": "...", 
                        "emotional_state": "謹慎"
                    }

        return await asyncio.gather(*[_get_char_action(p) for p in profiles])

    async def draft_narrative(self, 
                             scene_cfg: dict, 
                             actions: List[dict], 
                             current_context: str, 
                             world_context: str, 
                             round_num: int,
                             triggered_foreshadowings: List[dict]) -> dict:
        """根據場景配置與角色行動生成敘事文本"""
        return await self.narrative.draft_round(
            scene_cfg, actions, current_context,
            world_context, round_num, triggered_foreshadowings
        )
