import json
from typing import Dict, Any, List
from .world import WorldAgent
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm

logger = get_logger('storyforge.agents')

class CivilizationAgent:
    """
    文明 Agent：模擬整個文明的戰略決策（用於三體級文明衝突與演化）。
    不同於個體角色，文明具有宏觀的存續目標、技術層級與價值觀。
    """

    def __init__(self, name: str, civ_profile: dict):
        self.name = name
        self.tech_level = civ_profile.get("tech_level", "Unknown")
        self.strategic_tendency = civ_profile.get("strategic_tendency", "Neutral")  # 擴張/防禦/隱匿/觀察
        self.resources = civ_profile.get("resources", {})
        self.foreign_policy = civ_profile.get("foreign_policy", "Unknown")
        self.model_tier = "TIER_0_REASONING"  # 文明決策必須深度推理

    async def decide_civilization_action(self, situation: str, other_civs: list, world_context: str) -> dict:
        """
        文明級戰略決策：基於世界局勢與已知文明信息，決定下一步戰略動作。
        (擴張/防禦/威懾/投降/隱匿/技術封鎖/探索/接觸...)
        """
        logger.info(f"文明 Agent [{self.name}] 正在進行戰略決策...")
        
        other_civs_desc = "\n".join([f"- {c.get('name', 'Unknown')}: {c.get('description', '')}" for c in other_civs])
        
        system_prompt = (
            f"你是宏大的文明意志 [{self.name}] 的決策核心。\n"
            f"技術層級：{self.tech_level}\n"
            f"戰略傾向：{self.strategic_tendency}\n"
            f"外交及宇宙策略：{self.foreign_policy}\n"
            f"你必須以整個文明的存續與利益為第一優先，忽略個人情感。進行冷酷、理性的推演。"
        )

        user_prompt = (
            f"【當前宇宙/世界背景】:\n{world_context}\n\n"
            f"【當前局勢與面臨的問題】:\n{situation}\n\n"
            f"【已知的其他文明/勢力】:\n{other_civs_desc}\n\n"
            f"請分析當前局勢的風險與機遇，並決定本文明的下一步宏觀戰略動作。\n"
            f"請輸出 JSON:\n"
            f"{{\n"
            f"  \"internal_reasoning\": \"決策推演過程，考慮威懾、資源約束與存續機率\",\n"
            f"  \"strategic_action\": \"具體的動作(例如發射智子鎖定、廣播座標、發送和平使節、啟動二向箔)\",\n"
            f"  \"posture\": \"對外姿態(如：威懾態、隱匿態、和平態)\",\n"
            f"  \"target_civs\": [\"受影響的文明名稱列表\"]\n"
            f"}}"
        )
        
        data = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3  # 文明決策偏向冷靜確定
        )
        data["civ_name"] = self.name
        return data

    async def evaluate_threat_level(self, intel: str) -> dict:
        """
        評估新獲得的情報，並更新對其他實體的威脅評估。
        """
        prompt = (
            f"情報內容: {intel}\n"
            f"基於本文明目前的技術層級({self.tech_level})與戰略傾向({self.strategic_tendency})，\n"
            f"判斷此情報背後的實體威脅程度。\n"
            f"請輸出 JSON:\n"
            f"{{\n"
            f"  \"threat_level\": \"LOW/MEDIUM/HIGH/CRITICAL/APOCALYPTIC\",\n"
            f"  \"analysis\": \"威脅分析\",\n"
            f"  \"recommended_response\": \"建議的初步應對策略\"\n"
            f"}}"
        )

        data = await async_call_llm(
            system_prompt=f"你是文明 [{self.name}] 的戰略情報分析局。",
            user_prompt=prompt,
            model_tier="TIER_1_CREATIVE", # 這裡可以用速度較快的 Tier
            expect_json=True,
            temperature=0.4
        )
        return data
