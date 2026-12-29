import json
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm
from ..prompts.scenario import SCENARIO_CONFIG_SYSTEM_PROMPT

logger = get_logger('storyforge.agents')

class DirectorAgent:
    """導演 Agent：基於當前世界狀態、角色動機和危機時鐘，主動提供下一幕提案 (異步版)"""
    def __init__(self):
        self.model_tier = "TIER_0_REASONING"

    async def pitch_next_scene(self, world_rules: str, characters: list, world_states: list, clocks: dict, props: list, last_scene_summary: str) -> dict:
        logger.info("導演 Agent 正在腦暴下一幕劇情提案...")
        prompt = f"""請基於當前世界狀態，構思一个最具戲劇衝突的【下一幕劇情提案】。
【世界規則】：{world_rules}
【角色現狀】：{json.dumps(characters, ensure_ascii=False)}
【當前危機時鐘】：{json.dumps(clocks, ensure_ascii=False)}
【活躍伏筆】：{json.dumps(props, ensure_ascii=False)}
【上一幕總結】：{last_scene_summary}
輸出合法的JSON格式：{{ "pitch_title": "標題", "suggested_context": "背景設定", "suggested_intent": {{ "theme": "主題", "tone": "基調", "must_include": [] }}, "director_logic": "邏輯" }}"""
        
        data = await async_call_llm(
            system_prompt="你是頂尖的小說導演。",
            user_prompt=prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.8
        )
        if not data:
            data = {"pitch_title": "新篇章", "suggested_context": "..."}
        return data

    async def pitch_scenario(self, profiles: List[dict], world_context: str, story_premise: str, total_rounds: int, structure_hints: dict = None) -> dict:
        """生成完整場景序列"""
        profiles_desc = "\n".join([
            f"- {p.get('name', '?')}：{p.get('identity_core', p.get('archetype', ''))}，"
            f"欲望：{p.get('core_desire', '')}，恐懼：{p.get('core_fear', '')}"
            for p in profiles
        ])
        user_prompt = f"## 角色列表\n{profiles_desc}\n\n## 世界觀\n{world_context}\n\n" \
                      f"## 故事前提\n{story_premise}\n\n## 總輪次數\n{total_rounds}"

        # 注入結構類型指令
        if structure_hints:
            structure_section = f"\n\n## 敘事結構指令\n結構類型：{structure_hints.get('structure_type', 'LINEAR')}\n"
            director_note = structure_hints.get('director_note', '')
            if director_note:
                structure_section += f"導演指引：{director_note}\n"
            scene_source = structure_hints.get('scene_source', '')
            if scene_source:
                structure_section += f"場景驅動方式：{scene_source}\n"
            if structure_hints.get('info_isolation'):
                structure_section += "信息隔離：每個角色只知道自己的視角信息\n"
            if structure_hints.get('world_driven'):
                structure_section += "世界驅動：場景由世界資源和生態變化驅動\n"
            user_prompt += structure_section
        return await async_call_llm(
            system_prompt=SCENARIO_CONFIG_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.8
        )

    def apply_intervention(self, scene_config: dict, interventions: dict) -> dict:
        """應用導演干預（同步方法，不涉及LLM）"""
        if not interventions:
            return scene_config
        modified = scene_config.copy() if isinstance(scene_config, dict) else {}
        if interventions.get("override_scene"):
            modified.update(interventions["override_scene"])
        if interventions.get("force_emotion"):
            modified["atmosphere"] = interventions["force_emotion"]
        if interventions.get("inject_event"):
            modified["trigger_event"] = interventions["inject_event"]
            modified["tension_level"] = max(modified.get("tension_level", 0), 0.8)
        # --- 結構控制器指令透傳 ---
        if interventions.get("echo_directive"):
            modified["echo_directive"] = interventions["echo_directive"]
        if interventions.get("structural_position"):
            modified["structural_position"] = interventions["structural_position"]
        if interventions.get("focus_character"):
            modified["focus_character"] = interventions["focus_character"]
        return modified

    async def decide_world_master_action(self, current_context: str, world_context: str, tension_curve: List[float], plot_lock_status: dict) -> dict:
        """模擬 World Master 觀察與決策 (異步版)"""
        if plot_lock_status.get("is_locked", False):
            logger.info("Plot Locked: 強制使用 Simulate 模式")
            return {"action": "simulate", "reasoning": "劇情鎖定中，讓當前衝突自然演化", "intervention_details": None}
            
        current_tension = tension_curve[-1] if tension_curve else 0.5
        
        system_prompt = """You are the World Master -- an autonomous AI agent governing a living story world.
You observe the current narrative state and tension, deciding what should happen next.

You have THREE actions available:
1. "simulate" -- Let the world run naturally. Use when tensions are building or pacing is good.
2. "intervene" -- Create a specific dramatic event (e.g., natural disaster, sudden attack, secret revealed). Use sparingly when tension drops or story stagnates.
3. "focus" -- Steer the narrative toward a specific character. Use to shine light on marginalized viewpoints.

Return ONLY valid JSON:
{
  "reasoning": "brief analysis of current tension and pacing",
  "action": "simulate|intervene|focus",
  "intervention_details": {
      "inject_event": "brief event description (only if intervene)",
      "target_character": "character name (only if focus)",
      "plot_lock_rounds": 2 // request locking the storyline for N rounds if this is a major intervention
  }
}"""
        
        user_prompt = f"【世界觀與背景】:\n{world_context}\n\n【當前劇情上下文】:\n{current_context}\n\n【近期張力值】: {current_tension}"
        
        res = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.7
        )
        if not res:
            return {"action": "simulate", "reasoning": "Fallback", "intervention_details": None}
        return res
