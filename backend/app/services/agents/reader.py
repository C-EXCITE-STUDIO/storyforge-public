import json
import asyncio
from typing import List
from ...config import Config
from ...utils.logger import get_logger
from ..schemas.story_models import ReaderFeedback
from ...utils.llm_utils import async_call_llm

logger = get_logger("storyforge.agents.reader")

class ReaderSimulationAgent:
    """
    並行模擬多種讀者維度的 Agent (異步優化版)
    """
    def __init__(self):
        self.model_tier = "TIER_2_JSON"

        # 定義四種類型的讀者 Prompt
        self.personas = {
            "邏輯考據黨 (The Nitpicker)": (
                "你是一個『邏輯考據黨』讀者。你對小說中的設定Bug、戰力崩壞、行為邏輯漏洞極度敏感。\n"
                "你的評論風格：挑剔、眼光毒辣、喜歡找漏洞。字數限制：不要超過50字，要像一句真實的網友吐槽。"
            ),
            "情感CP粉絲 (The Shipper)": (
                "你是一個『情感粉絲』讀者。你最關心角色之間的互動、火花、情感拉扯（甜或虐都可以）。若角色變成無情的推劇情工具人你會非常生氣。\n"
                "你的評論風格：情感豐沛、感性、會為了角色落淚或尖叫。字數限制：不要超過50字，要像一句真實的網友推文。"
            ),
            "爽文節奏黨 (The Pacing Junkie)": (
                "你是一個『爽文節奏黨』讀者。你喜歡快節奏、不斷的反轉、打臉、懸念和高潮疊起。極度討厭水字數和漫長無聊的環境描寫。\n"
                "你的評論風格：性子急、直來直去，如果看爽了會狂讚，無聊了會直接說快睡著了。字數限制：不要超過50字，要像一句真實的短評。"
            ),
            "老書蟲評論家 (The Veteran Critic)": (
                "你是一個『老書蟲評論家』。你看過上萬本小說，對任何套路都免疫。你追求文筆的優美、立意深度和老套路中的新反轉。\n"
                "你的評論風格：客觀、居高臨下、帶著一絲文人氣息、點評辛辣。字數限制：不要超過50字，要像一句老道的神農試毒評論。"
            )
        }

    async def _evaluate_single_persona(self, persona_name: str, persona_prompt: str, text: str) -> ReaderFeedback:
        system_prompt = (
            f"{persona_prompt}\n\n"
            "請以JSON格式返回你的評價結果（必須包含以下字段）：\n"
            "{\n"
            '  "score": 滿意度打分(0-100的整數),\n'
            '  "comment": "你的簡短書評(50字以內)",\n'
            '  "focus_area": "這段情節最突出的點(3~5個字，例: 戰鬥高潮、邏輯硬傷、感情細膩)"\n'
            "}"
        )

        user_prompt = f"請閱讀以下最新章節內容，並給出你的讀者反饋：\n\n【章節內容】：\n{text[:6000]}"

        try:
            data = await async_call_llm(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model_tier=self.model_tier,
                expect_json=True,
                temperature=0.7
            )

            return ReaderFeedback(
                persona=persona_name,
                score=data.get("score", 70),
                comment=data.get("comment", "沒有評論。"),
                focus_area=data.get("focus_area", "未提供")
            )
        except Exception as e:
            logger.error(f"讀者 [{persona_name}] 評價失敗: {e}")
            return ReaderFeedback(
                persona=persona_name,
                score=50,
                comment=f"讀取數據失敗...",
                focus_area="系統錯誤"
            )

    async def simulate_readers(self, narrative_text: str) -> List[ReaderFeedback]:
        """並行執行所有讀者評價"""
        tasks = []
        for name, prompt in self.personas.items():
            tasks.append(self._evaluate_single_persona(name, prompt, narrative_text))

        results = await asyncio.gather(*tasks)
        return list(results)
