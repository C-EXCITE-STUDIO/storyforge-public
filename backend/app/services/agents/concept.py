"""
三體級科學概念引導引擎 (Concept Agent)
=====================================
負責對世界觀設定中的科學、哲學、超自然概念進行推演，
並作為 CONCEPT_DRIVEN 結構中的核心場景驅動源。
角色在這種結構下，是概念的「載體和反應器」，而非主動驅動者。
"""
import json
from typing import Dict, Any, List
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm

logger = get_logger('storyforge.agents.concept')

class ConceptAgent:
    """科學/哲學概念驅動 Agent"""

    def __init__(self):
        # 概念推演需要極強的邏輯能力
        self.reasoning_tier = "TIER_0_REASONING" 
        self.creative_tier = "TIER_1_CREATIVE"

    async def extract_core_concepts(self, world_context: str, world_laws: list) -> List[Dict[str, Any]]:
        """
        從世界觀和法則中提取可推演的核心概念。
        
        Args:
            world_context: 世界觀設定文本
            world_laws: 世界法則列表
            
        Returns:
            [{name, category, implications, conflict_potential, deducible_scenarios}]
        """
        law_block = "\n".join([f"- {l.get('law_name', '')}: {l.get('content', '')}" for l in world_laws])
        prompt = f"""請從以下世界觀和法則中，提取出最具推演潛力的核心「概念」（如：黑暗森林法則、降維打擊、思想鋼印、時間膨脹）。
        
【世界觀設定】：
{world_context}

【世界法則】：
{law_block}

請輸出 JSON 格式的列表：
{{
  "concepts": [
    {{
      "name": "概念名稱",
      "category": "物理/生物/社會學/哲學/玄學",
      "description": "概念的簡要定義",
      "implications": "如果這個概念是真實的，會對文明或個體產生什麼極端影響？",
      "conflict_potential": "這個概念如何引發個體之間、文明之間、或人與宇宙的衝突？",
      "deducible_scenarios": ["可以展示此概念威力的具體場景構想1", "場景構想2"]
    }}
  ]
}}"""
        data = await async_call_llm(
            system_prompt="你是頂尖的科幻架構師和硬核邏輯推演專家，擅長像劉慈欣一樣，從一個極致的科學概念推演出整個文明的悲劇與史詩。",
            user_prompt=prompt,
            model_tier=self.reasoning_tier,
            expect_json=True,
            temperature=0.3
        )
        return data.get("concepts", []) if data else []

    async def generate_concept_scene(self, concept: dict, characters: list,
                                      current_context: str, round_num: int) -> dict:
        """
        以「概念」為種子生成場景（CONCEPT_DRIVEN 模式）。
        角色此時是被拋入概念奇觀中的觀測者或受害者。
        
        Args:
            concept: 核心概念字典
            characters: 在場角色列表
            current_context: 當前故事上下文
            round_num: 當前推演輪次
            
        Returns:
            場景配置字典（包含 location, atmosphere, tension_level, trigger_event, focus_character, echo_directive）
        """
        char_block = "\n".join([f"- {c.get('name', '未知')}: {c.get('beliefs', '')}" for c in characters])
        
        prompt = f"""請基於給定的「核心概念」，設計下一輪的推演場景。
在這種模式下，環境是主角，概念是驅動力，人類角色只是展現概念威力的受體或觀測者。

【本輪驅動概念】：
名稱：{concept.get('name')}
描述：{concept.get('description')}
潛在影響：{concept.get('implications')}
衝突潛力：{concept.get('conflict_potential')}

【在場角色】：
{char_block}

【前情摘要】：
{current_context[-1500:]}

請輸出 JSON 格式的場景設計：
{{
  "location": "場景地點",
  "atmosphere": "場景氛圍 (如：死寂、宏大、令人窒息的理性)",
  "tension_level": 0.0到1.0之間的浮點數,
  "trigger_event": "一個由該概念引發的具體客觀異常事件 (如：倒計時出現在視網膜上、宇宙閃爍、三日凌空)。不要寫人的反應，只寫客觀發生的事。",
  "focus_character": "最適合觀測此概念威力的角色名",
  "echo_directive": "給這一段敘事的寫作指引（例如：著重描寫巨觀的冷酷，角色的渺小感，或科學原理的精妙）"
}}"""
        data = await async_call_llm(
            system_prompt="你是頂尖的科幻導演。你需要設計能完美展現「科學概念奇觀」的封閉或極端場景。",
            user_prompt=prompt,
            model_tier=self.creative_tier,
            expect_json=True,
            temperature=0.7
        )
        if not data:
            return {"location": "未知觀測站", "atmosphere": "異常", "tension_level": 0.8, "trigger_event": f"發生了與「{concept.get('name')}」相關的異常。"}
        return data

    async def evaluate_concept_integrity(self, narrative: str, active_concepts: list) -> dict:
        """
        檢測敘事中的科學概念是否被正確表達（防止變成民科或玄幻）。
        
        Args:
            narrative: 生成的敘事文本
            active_concepts: 本輪活躍的概念列表
            
        Returns:
            {integrity_score, inaccuracies[], suggestions[]}
        """
        concept_block = "\n".join([f"- {c.get('name', '')}: {c.get('description', '')}" for c in active_concepts])
        
        if not concept_block.strip():
             return {"integrity_score": 100, "inaccuracies": [], "suggestions": []}

        prompt = f"""請以嚴謹的科學編輯視角，審查以下小說段落中對核心概念的描寫是否符合邏輯、一致且不犯低級錯誤（即防民科檢測）。

【本文核心概念】：
{concept_block}

【待審核文本】：
{narrative}

請輸出 JSON：
{{
  "integrity_score": 0到100的打分 (低於 70 代表存在嚴重的邏輯或科學錯誤，需要重寫),
  "inaccuracies": ["指出的具體謬誤1", "指出的具體謬誤2"],
  "suggestions": ["修改建議1", "修改建議2"]
}}"""
        data = await async_call_llm(
            system_prompt="你是專職把關硬科幻邏輯的科學審閱員。你的任務是抓蟲、找邏輯漏洞。",
            user_prompt=prompt,
            model_tier=self.reasoning_tier,
            expect_json=True,
            temperature=0.2
        )
        if not data:
            return {"integrity_score": 85, "inaccuracies": [], "suggestions": []}
        return data
