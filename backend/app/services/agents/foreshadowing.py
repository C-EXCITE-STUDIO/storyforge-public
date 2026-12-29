import json
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm
from ..schemas.story_models import Foreshadowing
from ..prompts.foreshadowing import FORESHADOWING_EVALUATION_PROMPT

logger = get_logger('storyforge.agents')

class ForeshadowingAgent:
    """伏筆追蹤 Agent：監控劇情伏筆的觸發時機 (異步版)"""
    def __init__(self):
        self.model_tier = "TIER_2_JSON"

    async def check_foreshadowings(self, round_num: int, scene: dict, actions: List[dict],
                             previous_context: str,
                             foreshadowings: List[Foreshadowing]) -> List[str]:
        """伏筆檢測 (異步版)"""
        pending = [f for f in foreshadowings if not f.is_triggered]
        if not pending:
            return []

        foreshadowing_list = "\n".join([
            f"- ID: {f.id} | 描述: {f.description} | 觸發條件: {f.trigger_condition}"
            for f in pending
        ])
        situation = f"場景：{scene.get('location', '')} — {scene.get('atmosphere', '')}\n"
        for a in actions:
            situation += f"{a.get('character_name', '?')}：{a.get('description', '')}\n"
        situation += f"\n前情：{previous_context[-1000:]}"

        # 這裡原來的 Prompt 直接作為 User Prompt 使用（根據代碼邏輯）
        user_prompt = FORESHADOWING_EVALUATION_PROMPT.format(
            foreshadowing_list=foreshadowing_list,
            round_num=round_num,
            situation=situation
        )
        result = await async_call_llm(
            system_prompt="你是伏筆監督助手。",
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3
        )
        return result.get("triggered_ids", [])
