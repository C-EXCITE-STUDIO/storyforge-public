import json
import random
import asyncio
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm

logger = get_logger('storyforge.agents')

class MutationAgent:
    """變異 Agent：負責提取狀態變更，實現長線相互演化 (異步版)"""
    def __init__(self, chain_rules: list = None):
        self.model_tier = "TIER_2_JSON"
        self.chain_rules = chain_rules or [
            {"trigger": "重大傷亡", "effects": ["士氣嚴重打擊，部下開始逃亡", "受害者家屬的復仇計劃啟動"], "probability": 0.8},
            {"trigger": "秘密洩露", "effects": ["原本堅固的信任鏈斷裂", "關鍵配角的陣營立場開始動搖"], "probability": 0.6},
            {"trigger": "正式結盟", "effects": ["兩方勢力開始情報共享", "資源合併，實力大增"], "probability": 0.7},
            {"trigger": "嚴重背叛", "effects": ["不死不休的追殺令", "旁觀者陷入極度恐慌，人人自危"], "probability": 0.9},
        ]
        
    async def mutate_character(self, character_name: str, profile: dict, final_content: str) -> dict:
        logger.info(f"Mutation Agent 正在推演 [{character_name}] 的靈魂重塑...")

        # P0 因果链字段
        ghost_wound = profile.get('ghost_wound', '')
        core_lie = profile.get('core_lie', '')
        external_want = profile.get('external_want', '')
        internal_need = profile.get('internal_need', '')
        arc_type = profile.get('arc_type', 'POSITIVE_CHANGE')
        would_never = profile.get('would_never', [])
        would_always = profile.get('would_always', [])

        # 构建因果链上下文
        causal_chain_section = ""
        if ghost_wound:
            causal_chain_section += f"\n【核心創傷】：{ghost_wound}"
        if core_lie:
            causal_chain_section += f"\n【核心謊言】：{core_lie}"
        if external_want:
            causal_chain_section += f"\n【外在渴望】：{external_want}"
        if internal_need:
            causal_chain_section += f"\n【內在需求】：{internal_need}"
        if arc_type:
            causal_chain_section += f"\n【弧線類型】：{arc_type}"
        if would_never:
            causal_chain_section += f"\n【絕不做】：{json.dumps(would_never, ensure_ascii=False)}"
        if would_always:
            causal_chain_section += f"\n【必定做】：{json.dumps(would_always, ensure_ascii=False)}"

        prompt = f"""你是故事狀態演化引擎。請閱讀最新的故事定稿，並分析角色【{character_name}】的身體、心理以及核心動機是否發生了改變。

【身份核心】：{profile.get('identity')}
【原型】：{profile.get('archetype')}
【核心欲望】：{profile.get('core_desire')}
【核心恐懼】：{profile.get('core_fear')}{causal_chain_section}
【當前信念】：{json.dumps(profile.get('beliefs', []), ensure_ascii=False)}
【長期目標】：{profile.get('long_term_goal')}
【當前動機】：{profile.get('current_motive')}
【當前狀態】：{profile.get('status')}
【性格特質】：{json.dumps(profile.get('traits', []), ensure_ascii=False)}

【最新故事定稿】：
{final_content}

請輸出合法的JSON格式：
{{
    "status": "角色最新的物理/社會狀態",
    "current_motive": "如果舊動機已解決/廢棄，寫新的。否則保持原樣。",
    "beliefs": ["更新後的信念列表"],
    "traits": ["更新後的完整特質列表"],
    "inner_change": "簡述角色的內心演變過程",
    "lie_shift": false,
    "core_lie_evolution": "如果角色的核心謊言在本輪發生了變化（動搖/加強/轉變），描述變化。否則為空字串。",
    "arc_progress": "本輪角色的弧線進展描述。POSITIVE_CHANGE角色是否質疑了謊言？TRAGEDY角色是否更深陷？STEADFAST角色是否堅持了信念？",
    "boundary_broken": "如果角色在本輪違反了 would_never 或未能履行 would_always，記錄哪條被打破及原因。否則為空字串。"
}}"""
        data = await async_call_llm(
            system_prompt="你是故事狀態演化引擎。",
            user_prompt=prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3
        )
        if not data:
            data = {
                "status": profile.get("status"),
                "current_motive": profile.get("current_motive"),
                "beliefs": profile.get("beliefs"),
                "traits": profile.get("traits"),
                "lie_shift": False,
                "core_lie_evolution": "",
                "arc_progress": "",
                "boundary_broken": "",
            }
        return data

    async def mutate_world(self, final_content: str, current_clocks: dict, current_props: list) -> dict:
        logger.info(f"Mutation Agent 正在推演 世界環境、時鐘與伏筆的變異...")
        prompt = f"""你是世界狀態演化引擎。請閱讀最新的故事定稿，提取事實變更、推進時鐘，並追蹤【伏筆與道具】。

【當前世界危機時鐘】: {json.dumps(current_clocks, ensure_ascii=False)}
【當前活躍伏筆/道具】: {json.dumps(current_props, ensure_ascii=False)}

【最新故事定稿】：
{final_content}

請輸出合法的JSON格式：
{{
    "world_mutations": [ {{ "key": "事實名稱", "value": "最新狀態" }} ],
    "clocks_update": {{ "時鐘名稱": {{ "action": "advance|create|remove", "ticks_added": 1, "reason": "原因" }} }},
    "props_update": [ {{ "name": "道具名", "action": "create|update|resolve", "current_owner": "持有者", "description": "描述", "is_resolved": false, "origin": "道具來源/起源（如：某角色在第三章打造）", "previous_owners": ["前任持有者1"], "narrative_function": "敘事功能（chekhov_gun/macguffin/red_herring/symbol）" }} ]
}}"""
        data = await async_call_llm(
            system_prompt="你是世界狀態演化引擎。",
            user_prompt=prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3
        )
        if not data:
            data = {"world_mutations": [], "clocks_update": {}, "props_update": []}
        return data

    async def mutate_relationships(self, character_names: list, final_content: str) -> list:
        logger.info(f"Mutation Agent 正在計算角色間的情感矩陣演化...")
        prompt = f"""分析以下角色兩兩之間的【情感數值變化】(-20到+20)。
角色列表：{character_names}
【最新定稿】：{final_content}
輸出合法的JSON數組：
[ {{ "source": "誰對...", "target": "...誰", "trust_change": 5, "fear_change": -10, "affection_change": 0, "reason": "原因" }} ]"""
        data = await async_call_llm(
            system_prompt="你是一個情感推演引擎。",
            user_prompt=prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3
        )
        if not data:
            return []
        if isinstance(data, list):
            return [d for d in data if isinstance(d, dict)]
        return []

    async def apply_mutations(self, narrative: str, profiles: List[dict]) -> Dict[str, Any]:
        """組合角色/關係/世界的變異分析，返回完整變異結果"""
        result = {"character_mutations": [], "relationship_changes": [], "world_mutations": []}

        try:
            # 角色變異
            for p in profiles:
                name = p.get("name", "")
                if not name:
                    continue
                try:
                    mut = await self.mutate_character(name, p, narrative)
                    if mut:
                        mut["name"] = name
                        result["character_mutations"].append(mut)
                except Exception as e:
                    logger.warning(f"mutate_character failed for {name}: {e}")

            # 關係變異
            try:
                names = [p.get("name", "") for p in profiles if p.get("name")]
                rels = await self.mutate_relationships(names, narrative)
                result["relationship_changes"] = rels or []
            except Exception as e:
                logger.warning(f"mutate_relationships failed: {e}")

            # 世界變異
            try:
                world = await self.mutate_world(narrative, {}, [])
                result["world_mutations"] = [world] if world else []
            except Exception as e:
                logger.warning(f"mutate_world failed: {e}")

        except Exception as e:
            logger.error(f"apply_mutations failed: {e}")

        return result

    async def extract_causality_chains(self, narrative_summary: str) -> List[dict]:
        logger.info("Mutation Agent 正在分析事件因果鏈 (Causality Chains)...")
        
        trigger_names = [r["trigger"] for r in self.chain_rules]

        prompt = f"""你是故事宇宙的「因果律」引擎。請分析以下最新發生的劇情，判斷是否明顯發生了以下核心觸發事件。
【最新劇情】：{narrative_summary}
【可能觸發的事件分類】：{json.dumps(trigger_names, ensure_ascii=False)}

返回合法的 JSON 數組，列出實際發生的觸發事件和其具體描述（如果沒有則返回 []）：
[
  {{ "trigger_type": "匹配上述的分類名", "cause_event": "劇本中發生的原事件描述" }}
]"""
        try:
            detected = await async_call_llm(
                system_prompt="你是因果律引擎",
                user_prompt=prompt,
                model_tier=self.model_tier,
                expect_json=True,
                temperature=0.3
            )

            results = []
            if isinstance(detected, list):
                for d in detected:
                    trigger_type = d.get("trigger_type")
                    cause_event = d.get("cause_event", "")
                    
                    rule = next((r for r in self.chain_rules if r["trigger"] == trigger_type), None)
                    if rule and random.random() <= rule["probability"]:
                        effect = random.choice(rule["effects"])
                        results.append({
                            "cause_event": cause_event,
                            "effect_type": trigger_type,
                            "consequence_description": f"由於【{cause_event}】，觸發了必然結果：{effect}。這將成為未來的隱藏背景。"
                        })
                        logger.info(f"觸發因果律: [{trigger_type}] -> {effect}")
            return results
        except Exception as e:
            logger.warning(f"Causality parsing failed: {e}")
            return []
