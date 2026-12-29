import json
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ..schemas.story_models import CharacterIntent
from ...utils.llm_utils import async_call_llm

logger = get_logger('storyforge.agents')

class WorldAgent:
    """世界 Agent：法則捍衛者與客觀 DM (異步版)"""
    def __init__(self, world_rules: str = "", laws: list = None):
        self.world_rules = world_rules
        self.laws = laws or []
        self.reasoning_tier = "TIER_0_REASONING"
        self.json_tier = "TIER_2_JSON"

    def roll_d20(self, chaos_level: float) -> tuple[int, str]:
        import random
        if chaos_level <= 0: return 10, "正常 (10點)"
        roll = random.randint(1, 20)
        if roll == 1: tag = "大失敗 (1點) - 動作絕對搞砸！"
        elif 2 <= roll <= 9: tag = f"困難 ({roll}點)"
        elif 10 <= roll <= 15: tag = f"正常 ({roll}點)"
        elif 16 <= roll <= 19: tag = f"順利 ({roll}點)"
        else: tag = "大成功 (20點) - 獲得額外好處！"
        return roll, tag

    async def resolve_intents(self, base_context: str, intents: List[CharacterIntent], chaos_level: float = 0.5) -> str:
        logger.info(f"世界 Agent 正在裁定衝突與結果 (混沌值: {chaos_level})...")
        intent_texts = [f"- {i.character_name}: '{i.action_intent}' 【命運：{self.roll_d20(chaos_level)[1]}】" for i in intents]
        law_block = "\n".join([f"法則 [{l.get('law_name', '未知')}]: {l.get('content', '')} (違後果: {l.get('punishment', '')})" for l in self.laws])
        prompt = f"基礎規則：{self.world_rules}\n世界公理：\n{law_block}\n環境：{base_context}\n意圖：\n" + "\n".join(intent_texts) + "\n請嚴格遵守法則和命運檢定進行裁定。輸出純文本結果。"
        
        res = await async_call_llm(
            system_prompt="你是DM。",
            user_prompt=prompt,
            model_tier=self.reasoning_tier,
            expect_json=False,
            temperature=0.6 + (0.3 * chaos_level)
        )
        return res.get("content", "")

    async def verify_laws_and_state(self, current_state: dict, narrative_summary: str,
                                     laws: list = None) -> dict:
        """
        驗證敘事是否觸犯了世界法則，並返回結構化的違規報告。

        升級版（v2）：
        - violations 包含 severity（HARD = 必須修正 / SOFT = 警告但可接受）
        - 每個 violation 包含 correction 指令和法則懲罰
        - HARD 違規會觸發 engine 的 redraft 回路

        Args:
            current_state: 當前世界客觀狀態
            narrative_summary: 待驗證的敘事文本
            laws: WorldLawDB 記錄列表（含 law_name, content, punishment）
                  如為 None，使用 self.laws
        """
        active_laws = laws if laws is not None else self.laws
        if not active_laws:
            return {"violations": [], "new_state": current_state}

        law_block = "\n".join([
            f"[{l.get('law_name', '未知法則')}]: {l.get('content', '')}"
            f" (違反後果: {l.get('punishment', '未定義')})"
            for l in active_laws
        ])
        prompt = f"""請驗證以下劇情是否觸犯了世界公理法則。你必須像物理定律一樣絕對公正——不接受情節需要、不接受角色光環。

【世界法則】：
{law_block}

【客觀狀態】：
{json.dumps(current_state, ensure_ascii=False)}

【最新劇情】：
{narrative_summary}

對每個違規，判斷嚴重程度：
- HARD：直接違反物理/邏輯硬約束（如：光速不可超越但角色超光速旅行）→ 必須修正
- SOFT：輕微的世界觀不一致（如：時代錯用的詞彙）→ 記錄警告即可

請輸出 JSON：
{{
  "violations": [
    {{
      "law_name": "被違反的法則名稱",
      "description": "具體的違規描述",
      "severity": "HARD 或 SOFT",
      "correction": "如何修正此違規的具體指令",
      "punishment": "根據法則定義應施加的世界法則懲罰（如天譴、技術失效）"
    }}
  ],
  "new_state": {{"根據劇情更新的客觀狀態"}}
}}

如果沒有違規，返回空 violations 列表。"""
        data = await async_call_llm(
            system_prompt="你是絕對冷酷的世界意志和狀態機。世界法則不可違反，無論故事多精彩。",
            user_prompt=prompt,
            model_tier=self.json_tier,
            expect_json=True,
            temperature=0.2
        )
        if not data:
            return {"violations": [], "new_state": current_state}
        # 確保 violations 結構一致性
        for v in data.get("violations", []):
            if "severity" not in v:
                v["severity"] = "SOFT"
            if "correction" not in v:
                v["correction"] = ""
            if "description" not in v:
                v["description"] = str(v)
        return data

    async def advance_clock(self, clock: dict, active_concepts: list) -> dict:
        """
        推進時間紀元 (Phase 2)
        根據概念進度和基礎流速推進時間和科技層級
        """
        current_year = clock.get("current_year", 2024)
        tech_level = clock.get("tech_level", "基礎訊息時代")
        era = clock.get("era", "危機紀元")
        time_scale = clock.get("time_scale", 1.0)
        
        concept_block = "\n".join([f"- {c.get('name', '')}: {c.get('description', '')}" for c in active_concepts])
        
        prompt = f"""請根據目前的紀元狀態，以及世界上新出現/活躍的科學哲學概念，推演下一階段的時間進度。
        
【當前狀態】：
紀元: {era}
年份: {current_year}
科技水平: {tech_level}
基礎時間流速因子: {time_scale}

【活躍核心概念】：
{concept_block}

請輸出 JSON:
{{
  "advanced_years": 推進的年數 (根據流速和概念劇變程度決定，可能是 1，也可能是 100),
  "new_era": "新的紀元名稱 (若未發生根本性變革則保持原樣)",
  "new_tech_level": "新科技水平描述 (若科技爆發或倒退請更新)"
}}"""
        
        data = await async_call_llm(
            system_prompt="你是歷史學家和宏大敘事推演器，擅長把握文明演進的時間脈絡。",
            user_prompt=prompt,
            model_tier=self.reasoning_tier,
            expect_json=True,
            temperature=0.4
        )
        if not data:
            return {"advanced_years": int(1 * time_scale), "new_era": era, "new_tech_level": tech_level}
            
        return {
            "current_year": current_year + data.get("advanced_years", int(1 * time_scale)),
            "era": data.get("new_era", era),
            "tech_level": data.get("new_tech_level", tech_level),
            "time_scale": time_scale
        }
