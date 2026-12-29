"""
群體行為預測引擎 — StoryForge
基於 Agent-Based Model (ABM) 的群體行為模擬，
"""

import json
import re
import time
import uuid
import random
import math
import threading
from typing import Dict, Any, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from collections import defaultdict

from openai import OpenAI

from ..config import Config
from ..utils.logger import get_logger
from .character_profile_generator import CharacterProfile

logger = get_logger('storyforge.crowd_prediction')


# ─── 數據結構 ───

class Stance(str, Enum):
    """立場傾向"""
    SUPPORTIVE = "supportive"
    NEUTRAL = "neutral"
    OPPOSED = "opposed"
    UNCERTAIN = "uncertain"


class EmotionType(str, Enum):
    """情緒類型"""
    CALM = "calm"
    ANXIOUS = "anxious"
    ANGRY = "angry"
    FEARFUL = "fearful"
    HOPEFUL = "hopeful"
    DESPERATE = "desperate"
    DETERMINED = "determined"
    CONFUSED = "confused"


class ActionType(str, Enum):
    """群體中的行動類型"""
    SPEAK_PUBLIC = "speak_public"       # 公開表態
    SPEAK_PRIVATE = "speak_private"     # 私下交流
    ACT_DECISIVE = "act_decisive"       # 決定性行動
    OBSERVE = "observe"                 # 觀望
    PERSUADE = "persuade"               # 遊說他人
    CONSPIRE = "conspire"               # 密謀
    RETREAT = "retreat"                 # 退縮
    CONFRONT = "confront"               # 正面對抗
    NEGOTIATE = "negotiate"             # 談判
    BETRAY = "betray"                   # 背叛
    ALLY = "ally"                       # 結盟
    SACRIFICE = "sacrifice"             # 犧牲


@dataclass
class AgentState:
    """Agent 在模擬中的動態狀態"""
    agent_id: str
    name: str

    # 當前狀態
    stance: Stance = Stance.UNCERTAIN
    emotion: EmotionType = EmotionType.CALM
    emotion_intensity: float = 0.5          # 0-1
    confidence: float = 0.5                 # 0-1 對自己立場的信心
    influence: float = 0.5                  # 0-1 對他人的影響力
    visibility: float = 0.5                 # 0-1 被他人注意的程度

    # 社交網絡（運行時更新）
    trust_map: Dict[str, float] = field(default_factory=dict)    # agent_id -> trust_level
    perception_map: Dict[str, str] = field(default_factory=dict)  # agent_id -> "他們對我的態度"

    # 記憶（最近的行動）
    action_history: List[Dict[str, Any]] = field(default_factory=list)
    max_history: int = 10

    def add_action(self, action: Dict[str, Any]):
        self.action_history.append(action)
        if len(self.action_history) > self.max_history:
            self.action_history = self.action_history[-self.max_history:]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "stance": self.stance.value,
            "emotion": self.emotion.value,
            "emotion_intensity": self.emotion_intensity,
            "confidence": self.confidence,
            "influence": self.influence,
            "visibility": self.visibility,
            "trust_map": self.trust_map,
            "recent_actions": self.action_history[-3:],
        }


@dataclass
class PredictionEvent:
    """一個預測場景中的事件"""
    event_id: str = ""
    event_type: str = ""               # trigger/conflict/revelation/decision
    description: str = ""
    involved_agents: List[str] = field(default_factory=list)
    impact_scope: str = "local"        # local/regional/global
    intensity: float = 0.5             # 0-1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "description": self.description,
            "involved_agents": self.involved_agents,
            "impact_scope": self.impact_scope,
            "intensity": self.intensity,
        }


@dataclass
class AgentAction:
    """Agent 在一輪中的行動"""
    round_num: int
    agent_id: str
    agent_name: str
    action_type: ActionType
    description: str = ""
    dialogue: str = ""
    inner_thought: str = ""
    target_agent: str = ""
    stance_change: float = 0.0         # 立場變化量
    emotion_shift: str = ""            # 情緒變化描述
    impact_agents: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_num": self.round_num,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "action_type": self.action_type.value,
            "description": self.description,
            "dialogue": self.dialogue,
            "inner_thought": self.inner_thought,
            "target_agent": self.target_agent,
            "stance_change": self.stance_change,
            "emotion_shift": self.emotion_shift,
            "impact_agents": self.impact_agents,
        }


@dataclass
class RoundResult:
    """一輪預測的結果"""
    round_num: int
    event: Optional[PredictionEvent] = None
    actions: List[AgentAction] = field(default_factory=list)
    narrative: str = ""
    group_mood: Dict[str, Any] = field(default_factory=dict)
    key_developments: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_num": self.round_num,
            "event": self.event.to_dict() if self.event else None,
            "actions": [a.to_dict() for a in self.actions],
            "narrative": self.narrative,
            "group_mood": self.group_mood,
            "key_developments": self.key_developments,
        }


@dataclass
class CrowdPrediction:
    """群體預測的最終結果"""
    prediction_id: str = ""
    title: str = ""
    world_context: str = ""
    scenario_description: str = ""

    # 模擬配置
    total_rounds: int = 0
    total_agents: int = 0

    # 模擬結果
    rounds: List[Dict[str, Any]] = field(default_factory=list)

    # 群體分析
    stance_distribution: Dict[str, Any] = field(default_factory=dict)
    emotion_distribution: Dict[str, Any] = field(default_factory=dict)
    alliance_network: Dict[str, List[str]] = field(default_factory=dict)
    influence_ranking: List[Dict[str, Any]] = field(default_factory=list)
    key_turning_points: List[Dict[str, Any]] = field(default_factory=list)

    # 預測結論
    prediction_summary: str = ""
    likely_outcomes: List[str] = field(default_factory=list)
    risk_factors: List[str] = field(default_factory=list)
    narrative_arc: str = ""

    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "prediction_id": self.prediction_id,
            "title": self.title,
            "world_context": self.world_context,
            "scenario_description": self.scenario_description,
            "total_rounds": self.total_rounds,
            "total_agents": self.total_agents,
            "rounds": self.rounds,
            "stance_distribution": self.stance_distribution,
            "emotion_distribution": self.emotion_distribution,
            "alliance_network": self.alliance_network,
            "influence_ranking": self.influence_ranking,
            "key_turning_points": self.key_turning_points,
            "prediction_summary": self.prediction_summary,
            "likely_outcomes": self.likely_outcomes,
            "risk_factors": self.risk_factors,
            "narrative_arc": self.narrative_arc,
            "created_at": self.created_at,
        }


# ─── 情緒傳播模型 ───

class EmotionPropagation:
    """
    情緒傳播模型 — 基於元胞自動機的簡化版
    模擬群體情緒如何在 Agent 之間擴散
    """

    @staticmethod
    def propagate(
        source: AgentState,
        targets: List[AgentState],
        intensity: float = 0.1,
    ) -> Dict[str, float]:
        """
        計算情緒從 source 傳播到 targets 的影響

        影響力 = source.influence * intensity * trust_factor

        Returns:
            {agent_id: emotion_shift} 情緒偏移量
        """
        shifts = {}
        for target in targets:
            if target.agent_id == source.agent_id:
                continue

            # 信任因子：信任度高 → 更容易被影響
            trust = target.trust_map.get(source.agent_id, 0.0)
            trust_factor = 0.5 + 0.5 * trust  # 0.0~1.0 → 0.5~1.0

            # 可見度因子
            visibility_factor = source.visibility

            # 計算影響
            shift = source.influence * intensity * trust_factor * visibility_factor
            shifts[target.agent_id] = shift

        return shifts

    @staticmethod
    def apply_emotion_shift(agent: AgentState, shift: float, toward_emotion: EmotionType):
        """將情緒偏移應用到 Agent"""
        # 情緒強度變化
        agent.emotion_intensity = max(0.0, min(1.0, agent.emotion_intensity + abs(shift)))

        # 如果偏移量大，情緒可能轉變
        if abs(shift) > 0.15:
            agent.emotion = toward_emotion


# ─── 立場動力學 ───

class StanceDynamics:
    """
    立場動力學 — 簡化的 Hegselmann-Krause 模型
    Agent 的立場受到周圍信任的人的影響
    """

    @staticmethod
    def compute_influence(
        agent: AgentState,
        others: List[AgentState],
    ) -> Tuple[float, Stance]:
        """
        計算周圍 Agent 對目標 Agent 的立場影響

        Returns:
            (stance_shift, most_influential_stance)
        """
        if not others:
            return 0.0, agent.stance

        total_weight = 0.0
        stance_scores = defaultdict(float)

        for other in others:
            if other.agent_id == agent.agent_id:
                continue

            trust = agent.trust_map.get(other.agent_id, 0.0)
            weight = trust * other.influence * other.confidence

            if weight <= 0:
                continue

            # 只在信心範圍內被影響（bounded confidence）
            stance_distance = abs(_stance_to_number(other.stance) - _stance_to_number(agent.stance))
            if stance_distance > 2:  # 立場差太遠，不聽
                continue

            stance_scores[other.stance] += weight
            total_weight += weight

        if total_weight == 0:
            return 0.0, agent.stance

        # 找到最有影響力的立場
        most_influential = max(stance_scores, key=stance_scores.get)
        shift = (stance_scores[most_influential] / total_weight) * 0.1

        return shift, most_influential


def _stance_to_number(stance: Stance) -> float:
    """將立場轉為數值以便計算距離"""
    mapping = {
        Stance.SUPPORTIVE: 1.0,
        Stance.NEUTRAL: 0.0,
        Stance.OPPOSED: -1.0,
        Stance.UNCERTAIN: 0.0,
    }
    return mapping.get(stance, 0.0)


# ─── LLM Prompt 模板 ───

AGENT_DECISION_SYSTEM_PROMPT = """你是群體行為預測專家。你需要模擬一個角色在群體場景中會做出的行動。

**你必須輸出有效的JSON格式，不要輸出任何其他內容。**

## 輸出格式

```json
{
    "action_type": "speak_public|speak_private|act_decisive|observe|persuade|conspire|retreat|confront|negotiate|betray|ally|sacrifice",
    "description": "行動描述（第三人称，1-2句話）",
    "dialogue": "角色說的話（如果有）",
    "inner_thought": "內心獨白（真實想法，可以和表面矛盾）",
    "target_agent": "行動目標角色名（無則空）",
    "expected_impact": "這個行動預計會影響哪些人",
    "confidence_level": 0.7
}
```

## 決策原則

1. **忠於人設** — 行動必須和 core_desire、core_fear、core_flaw 一致
2. **考慮群體動態** — 這個行動在群體中會引起什麼反應
3. **情感真實** — 角色的情緒狀態要影響決策
4. **策略性思考** — 角色會考慮自己的利益和風險
5. **立場合理** — 根據角色當前立場和信心做決定
"""

ROUND_NARRATIVE_SYSTEM_PROMPT = """你是群體行為分析專家。根據一輪群體模擬中所有角色的行動，生成群體敘事和分析。

**你必須輸出有效的JSON格式，不要輸出任何其他內容。**

## 輸出格式

```json
{
    "narrative": "群體敘事（200-400字，描述群體動態和關鍵事件）",
    "group_mood": {
        "dominant_emotion": "主要情緒",
        "tension_level": 0.7,
        "fragmentation": 0.3,
        "consensus_level": 0.4
    },
    "key_developments": ["發展1", "發展2"],
    "turning_point": false
}
```
"""

SCENARIO_GENERATION_SYSTEM_PROMPT = """你是群體行為預測場景設計師。根據角色群體和世界觀，設計一系列觸發事件來預測群體走向。

**你必須輸出有效的JSON格式，不要輸出任何其他內容。**

## 輸出格式

```json
{
    "title": "預測場景標題",
    "central_question": "這次預測要回答的核心問題",
    "events": [
        {
            "round": 1,
            "event_type": "trigger|conflict|revelation|decision",
            "description": "事件描述",
            "involved_roles": ["涉及的角色的原型/類型"],
            "intensity": 0.6
        }
    ]
}
```

## 設計原則

1. **事件遞進** — 強度從低到高，逐步升壓
2. **涉及多方** — 每個事件至少影響 2 個角色
3. **引發分歧** — 好的預測場景會讓角色產生不同意見
4. **現實合理** — 事件要符合世界觀設定
"""


# ─── 群體預測引擎 ───

class CrowdPredictionEngine:
    """
    群體行為預測引擎

    輸入：角色人設 + 世界觀 + 預測場景
    輸出：群體行為預測結果（含立場分布、情緒擴散、聯盟網絡）
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
    ):
        self.api_key = api_key or Config.LLM_API_KEY
        self.base_url = base_url or Config.LLM_BASE_URL
        self.model_name = model_name or Config.LLM_MODEL_NAME

        if not self.api_key:
            raise ValueError("LLM_API_KEY 未配置")

        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )

    def predict(
        self,
        profiles: List[CharacterProfile],
        world_context: str,
        scenario_description: str = "",
        total_rounds: int = 0,
        progress_callback: Optional[Callable[[str, float, str], None]] = None,
    ) -> CrowdPrediction:
        """
        運行群體行為預測

        Args:
            profiles: 角色人設列表
            world_context: 世界觀描述
            scenario_description: 預測場景描述（用戶想探索的問題）
            total_rounds: 總輪數（0=自動）
            progress_callback: 進度回調 (stage, ratio, message)

        Returns:
            CrowdPrediction
        """
        prediction_id = f"pred_{uuid.uuid4().hex[:12]}"
        logger.info(f"開始群體預測 {prediction_id}: {len(profiles)} 個角色")

        def _progress(stage: str, ratio: float, msg: str):
            if progress_callback:
                progress_callback(stage, ratio, msg)

        # 1. 初始化 Agent 狀態
        _progress("initializing", 0.0, "初始化群體狀態...")
        agent_states = self._init_agent_states(profiles)

        # 2. 生成預測場景
        _progress("configuring", 0.05, "生成預測場景...")
        scenario = self._generate_scenario(
            profiles=profiles,
            world_context=world_context,
            scenario_description=scenario_description,
            total_rounds=total_rounds,
        )

        events = scenario.get("events", [])
        if not events:
            events = self._default_events(len(profiles))

        total = len(events)
        title = scenario.get("title", "群體行為預測")
        logger.info(f"場景生成完成: {title}, {total} 個事件")

        # 3. 逐輪模擬
        round_results = []
        context_history = ""

        for i, event_config in enumerate(events):
            round_num = i + 1
            progress_ratio = 0.1 + (i / total) * 0.75
            _progress("running", progress_ratio, f"模擬第 {round_num}/{total} 輪...")

            event = PredictionEvent(
                event_id=f"evt_{round_num}",
                event_type=event_config.get("event_type", "trigger"),
                description=event_config.get("description", ""),
                involved_agents=[],
                impact_scope=event_config.get("impact_scope", "local"),
                intensity=event_config.get("intensity", 0.5),
            )

            logger.info(f"--- 第 {round_num} 輪: {event.description[:50]} ---")

            # 3a. 每個 Agent 做行動決策
            actions = []
            for agent_state in agent_states:
                action = self._agent_decide(
                    agent_state=agent_state,
                    event=event,
                    all_states=agent_states,
                    context_history=context_history,
                    world_context=world_context,
                    round_num=round_num,
                )
                actions.append(action)
                logger.info(f"  {agent_state.name}: [{action.action_type.value}] {action.description[:50]}")

            # 3b. 應用情緒傳播和立場動力學
            self._apply_group_dynamics(agent_states, actions)

            # 3c. 生成本輪群體敘事
            narrative_result = self._generate_round_narrative(
                event=event,
                actions=actions,
                agent_states=agent_states,
                context_history=context_history,
                world_context=world_context,
                round_num=round_num,
            )

            round_result = RoundResult(
                round_num=round_num,
                event=event,
                actions=actions,
                narrative=narrative_result.get("narrative", ""),
                group_mood=narrative_result.get("group_mood", {}),
                key_developments=narrative_result.get("key_developments", []),
            )
            round_results.append(round_result)

            # 更新歷史上下文
            context_history += f"\n\n第{round_num}輪：{round_result.narrative}"
            if len(context_history) > 6000:
                parts = context_history.split("\n\n第")
                if len(parts) > 3:
                    context_history = "\n\n第" + "\n\n第".join(parts[-3:])

        # 4. 生成預測結論
        _progress("analyzing", 0.9, "生成群體預測分析...")
        conclusion = self._generate_conclusion(
            round_results=round_results,
            agent_states=agent_states,
            world_context=world_context,
            scenario=scenario,
        )

        # 5. 計算群體統計
        stance_dist = self._compute_stance_distribution(agent_states)
        emotion_dist = self._compute_emotion_distribution(agent_states)
        alliance_net = self._compute_alliance_network(agent_states)
        influence_rank = self._compute_influence_ranking(agent_states)
        turning_points = self._find_turning_points(round_results)

        # 6. 構建最終預測結果
        prediction = CrowdPrediction(
            prediction_id=prediction_id,
            title=title,
            world_context=world_context,
            scenario_description=scenario_description or scenario.get("central_question", ""),
            total_rounds=total,
            total_agents=len(profiles),
            rounds=[r.to_dict() for r in round_results],
            stance_distribution=stance_dist,
            emotion_distribution=emotion_dist,
            alliance_network=alliance_net,
            influence_ranking=influence_rank,
            key_turning_points=turning_points,
            prediction_summary=conclusion.get("summary", ""),
            likely_outcomes=conclusion.get("likely_outcomes", []),
            risk_factors=conclusion.get("risk_factors", []),
            narrative_arc=conclusion.get("narrative_arc", ""),
        )

        logger.info(f"群體預測完成: {title}, {total} 輪, {len(profiles)} 個角色")
        _progress("completed", 1.0, "預測完成")

        return prediction

    def _init_agent_states(self, profiles: List[CharacterProfile]) -> List[AgentState]:
        """從角色人設初始化 Agent 狀態"""
        states = []

        for i, profile in enumerate(profiles):
            # 根據人設推斷初始立場
            stance = Stance.UNCERTAIN
            if profile.role_in_story in ("protagonist", "hero"):
                stance = Stance.SUPPORTIVE
            elif profile.role_in_story in ("antagonist", "villain"):
                stance = Stance.OPPOSED

            # 根據性格推斷初始情緒
            emotion = EmotionType.CALM
            if profile.emotional_baseline in ("暴躁", "焦慮"):
                emotion = EmotionType.ANXIOUS
            elif profile.emotional_baseline in ("憂鬱",):
                emotion = EmotionType.FEARFUL
            elif profile.emotional_baseline in ("開朗",):
                emotion = EmotionType.HOPEFUL

            # 根據角色定位推斷影響力
            influence = 0.5
            if profile.role_in_story in ("leader", "emperor", "ceo"):
                influence = 0.8
            elif profile.role_in_story in ("mentor", "master"):
                influence = 0.7
            elif profile.role_in_story in ("npc", "student"):
                influence = 0.3

            agent = AgentState(
                agent_id=f"agent_{i}",
                name=profile.name,
                stance=stance,
                emotion=emotion,
                emotion_intensity=0.4 + random.uniform(0, 0.2),
                confidence=0.5 + random.uniform(-0.2, 0.2),
                influence=influence,
                visibility=influence * 0.8,
            )

            # 從角色人設的關係初始化信任地圖
            for rel in profile.relationships:
                target_name = rel.get("target", "")
                trust = rel.get("trust_level", 0.0)
                if target_name:
                    agent.trust_map[target_name] = trust

            states.append(agent)

        return states

    def _generate_scenario(
        self,
        profiles: List[CharacterProfile],
        world_context: str,
        scenario_description: str,
        total_rounds: int,
    ) -> Dict[str, Any]:
        """用 LLM 生成預測場景"""
        chars_desc = []
        for p in profiles:
            chars_desc.append(
                f"- {p.name}（{p.role_in_story}/{p.archetype}）："
                f"欲望={p.core_desire}，恐懼={p.core_fear}"
            )

        auto_rounds = max(4, min(8, len(profiles)))
        rounds = total_rounds if total_rounds > 0 else auto_rounds

        user_prompt = f"""## 世界觀
{world_context}

## 角色群體
{chr(10).join(chars_desc)}

## 預測問題
{scenario_description or '請設計一個能引發群體分歧的場景'}

## 要求
1. 設計 {rounds} 個觸發事件
2. 事件強度遞進（從低到高）
3. 每個事件至少涉及 2 個角色
4. 事件要能引發角色之間的分歧和衝突
5. 只輸出純 JSON"""

        return self._call_llm(
            system_prompt=SCENARIO_GENERATION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

    def _default_events(self, char_count: int) -> List[Dict[str, Any]]:
        """默認事件配置"""
        rounds = max(4, min(8, char_count))
        intensities = [0.3, 0.4, 0.6, 0.8, 0.9, 0.7, 0.5, 0.3][:rounds]
        types = ["trigger", "conflict", "revelation", "decision", "conflict", "revelation", "decision", "trigger"]

        events = []
        for i in range(rounds):
            events.append({
                "round": i + 1,
                "event_type": types[i] if i < len(types) else "trigger",
                "description": f"群體面臨第{i+1}個挑戰",
                "involved_roles": [],
                "intensity": intensities[i] if i < len(intensities) else 0.5,
            })
        return events

    def _agent_decide(
        self,
        agent_state: AgentState,
        event: PredictionEvent,
        all_states: List[AgentState],
        context_history: str,
        world_context: str,
        round_num: int,
    ) -> AgentAction:
        """讓 Agent 做行動決策（LLM 驅動）"""
        # 構建角色能觀察到的信息
        observed_actions = []
        for other in all_states:
            if other.agent_id == agent_state.agent_id:
                continue
            if other.action_history:
                latest = other.action_history[-1]
                observed_actions.append(f"{other.name}: {latest.get('description', '')}")

        # 構建附近角色的立場概況
        others_stance = []
        for other in all_states:
            if other.agent_id != agent_state.agent_id:
                others_stance.append(f"- {other.name}: 立場={other.stance.value}, 情緒={other.emotion.value}")

        user_prompt = f"""## 當前事件（第 {round_num} 輪）
{event.description}
強度：{event.intensity}

## 你能看到的群體狀態
{chr(10).join(others_stance)}

## 之前的行動
{chr(10).join(observed_actions[-5:]) if observed_actions else '無'}

## 歷史背景
{context_history[-2000:] if context_history else '模擬剛開始'}

---

請決定 **{agent_state.name}** 在這個場景中會怎麼做。

當前狀態：立場={agent_state.stance.value}, 情緒={agent_state.emotion.value}, 信心={agent_state.confidence:.1f}

要求：
1. action_type 必須是以下之一：speak_public, speak_private, act_decisive, observe, persuade, conspire, retreat, confront, negotiate, betray, ally, sacrifice
2. 行動要符合角色的核心欲望和恐懼
3. 只輸出純 JSON"""

        result = self._call_llm(
            system_prompt=AGENT_DECISION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        try:
            action_type = ActionType(result.get("action_type", "observe"))
        except ValueError:
            action_type = ActionType.OBSERVE

        action = AgentAction(
            round_num=round_num,
            agent_id=agent_state.agent_id,
            agent_name=agent_state.name,
            action_type=action_type,
            description=result.get("description", ""),
            dialogue=result.get("dialogue", ""),
            inner_thought=result.get("inner_thought", ""),
            target_agent=result.get("target_agent", ""),
            stance_change=0.0,
            emotion_shift=result.get("expected_impact", ""),
        )

        # 記錄到 Agent 歷史
        agent_state.add_action(action.to_dict())

        return action

    def _apply_group_dynamics(
        self,
        agent_states: List[AgentState],
        actions: List[AgentAction],
    ):
        """
        應用群體動力學：情緒傳播 + 立場更新

        這是區別於簡單 LLM 對話的核心：Agent 之間會互相影響
        """
        for action in actions:
            source = next((a for a in agent_states if a.agent_id == action.agent_id), None)
            if not source:
                continue

            # 1. 行動影響力
            action_impact = {
                ActionType.SPEAK_PUBLIC: 0.15,
                ActionType.ACT_DECISIVE: 0.2,
                ActionType.CONFRONT: 0.25,
                ActionType.PERSUADE: 0.18,
                ActionType.BETRAY: 0.3,
                ActionType.SACRIFICE: 0.35,
                ActionType.ALLY: 0.12,
                ActionType.CONSPIRE: 0.08,
                ActionType.RETREAT: 0.05,
                ActionType.OBSERVE: 0.02,
                ActionType.SPEAK_PRIVATE: 0.1,
                ActionType.NEGOTIATE: 0.15,
            }
            intensity = action_impact.get(action.action_type, 0.1)

            # 2. 情緒傳播
            shifts = EmotionPropagation.propagate(source, agent_states, intensity)
            for target in agent_states:
                shift = shifts.get(target.agent_id, 0.0)
                if abs(shift) > 0.01:
                    EmotionPropagation.apply_emotion_shift(target, shift, source.emotion)

            # 3. 如果行動有明確目標，更新信任關係
            if action.target_agent:
                target = next((a for a in agent_states if a.name == action.target_agent), None)
                if target:
                    if action.action_type in (ActionType.ALLY, ActionType.PERSUADE, ActionType.NEGOTIATE):
                        target.trust_map[source.name] = min(1.0, target.trust_map.get(source.name, 0.0) + 0.1)
                    elif action.action_type in (ActionType.BETRAY, ActionType.CONFRONT):
                        target.trust_map[source.name] = max(-1.0, target.trust_map.get(source.name, 0.0) - 0.2)

        # 4. 立場動力學更新
        for agent in agent_states:
            shift, influential_stance = StanceDynamics.compute_influence(agent, agent_states)
            if abs(shift) > 0.05:
                agent.confidence = max(0.0, min(1.0, agent.confidence + shift * 0.5))
                if shift > 0.15 and agent.stance != influential_stance:
                    # 高影響力可能改變立場
                    if random.random() < shift:
                        agent.stance = influential_stance

    def _generate_round_narrative(
        self,
        event: PredictionEvent,
        actions: List[AgentAction],
        agent_states: List[AgentState],
        context_history: str,
        world_context: str,
        round_num: int,
    ) -> Dict[str, Any]:
        """生成本輪群體敘事"""
        action_lines = []
        for a in actions:
            parts = [f"{a.agent_name}{a.description}"]
            if a.dialogue:
                parts.append(f"說：「{a.dialogue}」")
            action_lines.append("".join(parts))

        stance_summary = defaultdict(int)
        for s in agent_states:
            stance_summary[s.stance.value] += 1

        user_prompt = f"""## 第 {round_num} 輪事件
{event.description}

## 角色行動
{chr(10).join(action_lines)}

## 群體立場分布
支持: {stance_summary.get('supportive', 0)}, 中立: {stance_summary.get('neutral', 0)}, 反對: {stance_summary.get('opposed', 0)}, 不確定: {stance_summary.get('uncertain', 0)}

## 歷史
{context_history[-1500:] if context_history else '模擬開始'}

---

請生成本輪群體敘事和分析。只輸出純 JSON。"""

        return self._call_llm(
            system_prompt=ROUND_NARRATIVE_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

    def _generate_conclusion(
        self,
        round_results: List[RoundResult],
        agent_states: List[AgentState],
        world_context: str,
        scenario: Dict[str, Any],
    ) -> Dict[str, Any]:
        """生成預測結論"""
        rounds_summary = []
        for r in round_results:
            rounds_summary.append(
                f"第{r.round_num}輪：{r.narrative[:150]}"
            )

        stance_summary = defaultdict(int)
        for s in agent_states:
            stance_summary[s.stance.value] += 1

        user_prompt = f"""## 預測場景
{scenario.get('central_conflict', '') or scenario.get('central_question', '')}

## 各輪摘要
{chr(10).join(rounds_summary)}

## 最終群體狀態
立場分布：{dict(stance_summary)}
主要情緒：{[s.emotion.value for s in sorted(agent_states, key=lambda x: x.influence, reverse=True)[:5]]}

---

請生成群體行為預測結論。只輸出純 JSON：
{{"summary": "群體行為預測總結", "likely_outcomes": ["可能結果1", "可能結果2", "可能結果3"], "risk_factors": ["風險1", "風險2"], "narrative_arc": "故事弧線描述"}}"""

        return self._call_llm(
            system_prompt="你是群體行為預測分析師。輸出純 JSON。",
            user_prompt=user_prompt,
        )

    def _compute_stance_distribution(self, agent_states: List[AgentState]) -> Dict[str, Any]:
        """計算最終立場分布"""
        dist = defaultdict(int)
        for s in agent_states:
            dist[s.stance.value] += 1

        total = len(agent_states)
        return {
            "counts": dict(dist),
            "percentages": {k: round(v / total * 100, 1) for k, v in dist.items()},
            "details": [
                {"name": s.name, "stance": s.stance.value, "confidence": round(s.confidence, 2)}
                for s in agent_states
            ],
        }

    def _compute_emotion_distribution(self, agent_states: List[AgentState]) -> Dict[str, Any]:
        """計算情緒分布"""
        dist = defaultdict(int)
        for s in agent_states:
            dist[s.emotion.value] += 1

        return {
            "counts": dict(dist),
            "dominant": max(dist, key=dist.get) if dist else "calm",
            "average_intensity": round(sum(s.emotion_intensity for s in agent_states) / max(len(agent_states), 1), 2),
        }

    def _compute_alliance_network(self, agent_states: List[AgentState]) -> Dict[str, List[str]]:
        """計算聯盟網絡（基於信任度）"""
        network = {}
        for agent in agent_states:
            allies = []
            for other_id, trust in agent.trust_map.items():
                if trust > 0.5:
                    allies.append(other_id)
            if allies:
                network[agent.name] = allies

        return network

    def _compute_influence_ranking(self, agent_states: List[AgentState]) -> List[Dict[str, Any]]:
        """計算影響力排名"""
        ranking = sorted(agent_states, key=lambda x: x.influence, reverse=True)
        return [
            {
                "name": s.name,
                "influence": round(s.influence, 2),
                "stance": s.stance.value,
                "emotion": s.emotion.value,
            }
            for s in ranking
        ]

    def _find_turning_points(self, round_results: List[RoundResult]) -> List[Dict[str, Any]]:
        """找出轉折點"""
        turning_points = []
        for r in round_results:
            if r.group_mood.get("tension_level", 0) > 0.7:
                turning_points.append({
                    "round": r.round_num,
                    "type": "tension_peak",
                    "description": r.narrative[:100],
                })
            developments = r.key_developments
            if developments and len(developments) >= 2:
                turning_points.append({
                    "round": r.round_num,
                    "type": "multiple_developments",
                    "developments": developments,
                })

        return turning_points

    def _call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        """調用 LLM 並解析 JSON"""
        content = ""

        for attempt in range(max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.7 - (attempt * 0.1),
                    max_tokens=4096,
                )

                content = response.choices[0].message.content or ""

                if response.choices[0].finish_reason == "length":
                    content = self._fix_truncated_json(content)

                return json.loads(content)

            except json.JSONDecodeError as e:
                logger.warning(f"JSON 解析失敗 (attempt {attempt+1}): {str(e)[:80]}")
                fixed = self._try_fix_json(content)
                if fixed:
                    return fixed
            except Exception as e:
                logger.warning(f"LLM 調用失敗 (attempt {attempt+1}): {str(e)[:80]}")
                time.sleep(2 * (attempt + 1))

        return {}

    def _fix_truncated_json(self, content: str) -> str:
        content = content.strip()
        if content and content[-1] not in '",}]':
            content += '"'
        content += ']' * (content.count('[') - content.count(']'))
        content += '}' * (content.count('{') - content.count('}'))
        return content

    def _try_fix_json(self, content: str) -> Optional[Dict[str, Any]]:
        if not content:
            return None
        content = self._fix_truncated_json(content)
        match = re.search(r'\{[\s\S]*\}', content)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return None
