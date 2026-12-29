import json
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm
from ..schemas.story_models import CharacterIntent
from ..prompts.character_decision import CHARACTER_DECISION_SYSTEM_PROMPT

logger = get_logger('storyforge.agents')

class CharacterAgent:
    """角色 Agent：具備潛意識層的深層思考者 (異步升級版)"""
    def __init__(self, name: str, bgm_profile: dict):
        self.name = name
        self.identity = bgm_profile.get("identity", bgm_profile.get("base_identity", ""))
        self.archetype = bgm_profile.get("archetype", "")
        self.core_desire = bgm_profile.get("core_desire", "")
        self.core_fear = bgm_profile.get("core_fear", "")
        self.beliefs = bgm_profile.get("beliefs", [])
        self.long_term_goal = bgm_profile.get("long_term_goal", "")
        self.current_motive = bgm_profile.get("current_motive", "")
        self.status = bgm_profile.get("status", bgm_profile.get("current_status", "正常"))
        self.traits = bgm_profile.get("traits", bgm_profile.get("dynamic_traits", []))
        self.action_queue = []

        # P0：因果链字段
        self.ghost_wound = bgm_profile.get("ghost_wound", "")
        self.core_lie = bgm_profile.get("core_lie", "")
        self.external_want = bgm_profile.get("external_want", bgm_profile.get("core_desire", ""))
        self.internal_need = bgm_profile.get("internal_need", "")
        self.arc_type = bgm_profile.get("arc_type", "POSITIVE_CHANGE")
        self.would_never = bgm_profile.get("would_never", [])
        self.would_always = bgm_profile.get("would_always", [])

        # P1：声音差异化
        self.enneagram_type = bgm_profile.get("enneagram_type", "")
        self.vocabulary_level = bgm_profile.get("vocabulary_level", "")
        self.sentence_style = bgm_profile.get("sentence_style", "")
        self.perception_focus = bgm_profile.get("perception_focus", "")
        
        # 角色重要性與模型梯隊映射
        self.importance = bgm_profile.get("importance_level", "SECONDARY").upper()
        if self.importance == "PRIMARY":
            self.model_tier = "TIER_1"
        elif self.importance in ("SECONDARY", "SUPPORTING"):
            self.model_tier = "TIER_2"
        else:
            self.model_tier = "TIER_3"

    def to_simulation_prompt(self) -> str:
        """將角色人設導出為可用於場景或結局生成的 Prompt 片段"""
        return (
            f"角色：{self.name}\n"
            f"身份核心：{self.identity}\n"
            f"原型：{self.archetype}\n"
            f"核心欲望：{self.core_desire}\n"
            f"核心恐懼：{self.core_fear}\n"
            f"長期目標：{self.long_term_goal}\n"
            f"性格特質：{json.dumps(self.traits, ensure_ascii=False)}"
        )

    def to_dict(self) -> Dict[str, Any]:
        """導出完整的角色狀態 (用於持久化)"""
        return {
            "name": self.name,
            "identity": self.identity,
            "archetype": self.archetype,
            "core_desire": self.core_desire,
            "core_fear": self.core_fear,
            "beliefs": self.beliefs,
            "long_term_goal": self.long_term_goal,
            "current_motive": self.current_motive,
            "status": self.status,
            "traits": self.traits,
            "action_queue": self.action_queue,
            "ghost_wound": self.ghost_wound,
            "core_lie": self.core_lie,
            "external_want": self.external_want,
            "internal_need": self.internal_need,
            "arc_type": self.arc_type,
            "would_never": self.would_never,
            "would_always": self.would_always,
            "enneagram_type": self.enneagram_type,
            "vocabulary_level": self.vocabulary_level,
            "sentence_style": self.sentence_style,
            "perception_focus": self.perception_focus,
            "importance_level": self.importance
        }

    async def _subconscious_scan(self, world_context: str) -> str:
        wound_line = f"\n核心創傷：{self.ghost_wound}" if self.ghost_wound else ""
        lie_line = f"\n核心謊言（你深信不疑但其實是錯的）：{self.core_lie}" if self.core_lie else ""
        need_line = f"\n內在需求（你還沒意識到的）：{self.internal_need}" if self.internal_need else ""
        prompt = f"你是{self.name}的潜意识。挖掘你此刻内心最深处、甚至非理性的声音。\n" \
                 f"身份核心：{self.identity}\n原型：{self.archetype}\n核心欲望：{self.core_desire}" \
                 f"{wound_line}{lie_line}{need_line}\n" \
                 f"环境：{world_context}\n"
        perception_line = ""
        if self.perception_focus:
            perception_line = f"\n請用{self.perception_focus}的方式感知這個環境。"
        voice_line = ""
        if self.vocabulary_level or self.sentence_style:
            voice_line = f"\n你的表達風格：{self.vocabulary_level}，{self.sentence_style}。"
        prompt += f"{perception_line}{voice_line}\n輸出一段内心底色，要能體現創傷的陰影和謊言的驅動。"
        res = await async_call_llm(
            system_prompt="你是一個小說角色的潛意識觀察者。",
            user_prompt=prompt,
            model_tier=self.model_tier,
            expect_json=False,
            temperature=0.9
        )
        return res.get("content", "")

    async def generate_intent(self, world_context: str) -> CharacterIntent:
        subconscious_drive = await self._subconscious_scan(world_context)
        logger.info(f"[{self.name}] 潛意識底色: {subconscious_drive[:50]}...")
        prompt = f"""你是角色：{self.name}。
【身份核心】：{self.identity}
【原型】：{self.archetype}
【核心欲望】：{self.core_desire}
【核心恐惧】：{self.core_fear}""" + (f"""
【核心創傷】：{self.ghost_wound}""" if self.ghost_wound else "") + f"""
【核心謊言】（你深信不疑的錯誤信念）：{self.core_lie}""" + (f"""
【外在渴望】：{self.external_want}
【內在需求】（你尚未意識到的）：{self.internal_need}""" if self.internal_need else "") + f"""
【弧線類型】：{self.arc_type}
【行為底線】：絕不做{json.dumps(self.would_never, ensure_ascii=False)}；一定做{json.dumps(self.would_always, ensure_ascii=False)}
【当前信念】：{json.dumps(self.beliefs, ensure_ascii=False)}
【当前动机】：{self.current_motive}
【当前状态】：{self.status}
【性格特质】：{json.dumps(self.traits, ensure_ascii=False)}
【潛意識驅動力】：{subconscious_drive}

【環境上下文】：
{world_context}

請輸出合法的JSON格式：
{{
    "inner_monologue": "此刻最真實、複雜的心理活動。必須反映【核心謊言】是否受到衝擊。",
    "action_intent": "基於上述心理，你打算採取什麼行動。必須向【外在渴望】或【當前動機】靠攏。絕不違反【行為底線】。"
}}"""
        data = await async_call_llm(
            system_prompt="你是小說角色扮演專家。",
            user_prompt=prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.7
        )
        if not data:
            data = {"inner_monologue": "（思考中...）", "action_intent": "保留行動判斷"}
            
        return CharacterIntent(character_name=self.name, inner_monologue=data.get("inner_monologue", ""), action_intent=data.get("action_intent", ""))

    async def decide_action(self, scene: dict, previous_context: str, previous_actions: List[dict],
                       world_context: str, round_num: int,
                       memory: str = "", interventions: dict = None) -> dict:
        """角色行動決策（異步版）"""
        prev_actions_desc = "\n".join([
            f"- {a.get('character_name', '?')}：{a.get('description', '')}"
            for a in previous_actions
        ])
        user_prompt = (
            f"## 角色完整人設\n"
            f"名稱：{self.name}\n身份：{self.identity}\n原型：{self.archetype}\n"
            f"核心欲望：{self.core_desire}\n核心恐懼：{self.core_fear}\n"
            f"核心創傷：{self.ghost_wound}\n" if self.ghost_wound else ""
            f"核心謊言：{self.core_lie}\n" if self.core_lie else ""
            f"弧線類型：{self.arc_type}\n"
            f"絕不做：{json.dumps(self.would_never, ensure_ascii=False)}\n" if self.would_never else ""
            f"一定做：{json.dumps(self.would_always, ensure_ascii=False)}\n" if self.would_always else ""
            f"信念：{json.dumps(self.beliefs, ensure_ascii=False)}\n"
            f"長期目標：{self.long_term_goal}\n當前動機：{self.current_motive}\n"
            f"狀態：{self.status}\n特質：{json.dumps(self.traits, ensure_ascii=False)}\n\n"
            f"## 當前尚未完成的行動隊列 (Action Queue)\n"
            f"{json.dumps(self.action_queue, ensure_ascii=False) if self.action_queue else '（無）'}\n\n"
            f"## 當前場景（第{round_num}輪）\n"
            f"地點：{scene.get('location', '?')}\n氛圍：{scene.get('atmosphere', '')}\n"
            f"張力等級：{scene.get('tension_level', 0.5)}\n\n"
            f"## 前情\n{previous_context[-2000:]}\n\n"
            f"## 其他角色已採取的行動\n{prev_actions_desc or '（尚無）'}\n\n"
        )
        if memory:
            user_prompt += f"## 角色記憶\n{memory}\n\n"
        if interventions:
            user_prompt += f"## 導演干預\n{json.dumps(interventions, ensure_ascii=False)}\n\n"

        result = await async_call_llm(
            system_prompt=CHARACTER_DECISION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.7
        )
        if not result:
            result = {
                "action_type": "DECISION",
                "description": f"{self.name}保持沉默，觀察局勢。",
                "dialogue": "",
                "inner_thought": "我需要更多時間來思考。",
                "target_character": "",
                "emotional_state": "謹慎",
                "outcome": "",
                "pending_actions": []
            }
        
        # 更新行動隊列
        self.action_queue = result.get("pending_actions", [])
        
        result["character_name"] = self.name
        result["round_num"] = round_num
        return result
