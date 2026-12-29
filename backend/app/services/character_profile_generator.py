"""
角色人設生成器 — StoryForge 小说世界观版
从图谱中读取角色实体，用 LLM 生成深度人设
包含：核心欲望、核心恐惧、性格缺陷、能力、关系网、情感弧线
"""

import json
import re
import time
import uuid
import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from ..config import Config
from ..models.database import SessionLocal
from ..services.novel_graph import NovelGraph
from ..utils.logger import get_logger
from ..utils.llm_client import LLMClient
from .graph_entity_reader import EntityNode

logger = get_logger('storyforge.character_profile')


@dataclass
class CharacterProfile:
    """小说角色深度人设 (与 CharacterProfileDB 对齐)"""
    # 基本信息
    name: str
    identity: str = ""    # 核心身份 (原 base_identity)
    archetype: str = ""   # 原型：复仇者/理想主义者/背叛者/导师/守护者等
    role_in_story: str = "" # 主角/反派/配角/导师/路人

    # Vault-origin 基本描述
    aliases: List[str] = field(default_factory=list)  # 別名/代號列表
    age: str = ""      # 年齡
    gender: str = ""   # 性別
    occupation: str = ""  # 職業/身份

    # 核心驱动力
    core_desire: str = ""  # 核心欲望（= external_want，外在目标，推动情节）
    core_fear: str = ""    # 核心恐惧 — 这个角色最害怕什么
    core_flaw: str = ""    # 性格缺陷 — 这个角色的致命弱点

    # P0：因果链（Wound → Lie → Fear → Behavior）
    ghost_wound: str = ""      # 背故事创伤 — 角色过去的核心创伤事件
    core_lie: str = ""         # 核心谎言 — 角色因创伤而持有的错误信念
    external_want: str = ""    # 外在渴望 — 角色自以为需要的东西（驱动情节）
    internal_need: str = ""    # 内在需求 — 角色真正需要的成长（驱动弧线）
    arc_type: str = "POSITIVE_CHANGE"  # 弧线类型：POSITIVE_CHANGE / TRAGEDY / STEADFAST / CORRUPTION
    would_never: List[str] = field(default_factory=list)   # 行为硬约束：绝对不做的事
    would_always: List[str] = field(default_factory=list)  # 行为硬约束：一定会做的事

    # 叙事支柱
    beliefs: List[str] = field(default_factory=list) # 信念列表
    long_term_goal: str = "" # 长期目标
    current_motive: str = "" # 当前动机

    # 性格与状态
    traits: List[str] = field(default_factory=list) # 性格特质 (原 personality_traits)
    status: str = ""      # 当前物理/情绪状态 (原 emotional_baseline)
    decision_style: str = ""     # 决策风格：理性主导/感性主导/冲动型

    # 资源与表现
    inventory: List[str] = field(default_factory=list) # 物品/资源
    abilities: List[str] = field(default_factory=list) # 能力
    weaknesses: List[str] = field(default_factory=list) # 弱点
    appearance: str = ""   # 外貌描述
    secret: str = ""       # 秘密/隐藏信息

    # 关系态度（trust_level：-1.0 到 1.0）
    relationships: List[Dict[str, Any]] = field(default_factory=list)

    # 成长弧线
    emotional_arc: str = ""       # 情感弧线描述
    growth_direction: str = ""    # 成长方向

    # 模拟用
    pressure_response: str = ""   # 高压下的行为模式
    conflict_style: str = ""      # 冲突处理方式

    # P1：声音差异化
    enneagram_type: str = ""           # 九型人格类型（1-9），辅助因果链生成
    vocabulary_level: str = ""         # 词汇风格：学术/口语/古风/俚语/简洁有力
    sentence_style: str = ""           # 句式风格：短促有力/冗长细腻/碎片化/对仗工整
    perception_focus: str = ""         # 感知偏好：视觉主导/听觉敏感/动觉本能/直觉先知

    # 来源信息
    source_entity_uuid: Optional[str] = None
    source_entity_type: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "identity": self.identity,
            "archetype": self.archetype,
            "role_in_story": self.role_in_story,
            "aliases": self.aliases,
            "age": self.age,
            "gender": self.gender,
            "occupation": self.occupation,
            "core_desire": self.core_desire,
            "core_fear": self.core_fear,
            "core_flaw": self.core_flaw,
            "ghost_wound": self.ghost_wound,
            "core_lie": self.core_lie,
            "external_want": self.external_want,
            "internal_need": self.internal_need,
            "arc_type": self.arc_type,
            "would_never": self.would_never,
            "would_always": self.would_always,
            "beliefs": self.beliefs,
            "long_term_goal": self.long_term_goal,
            "current_motive": self.current_motive,
            "traits": self.traits,
            "status": self.status,
            "decision_style": self.decision_style,
            "inventory": self.inventory,
            "abilities": self.abilities,
            "weaknesses": self.weaknesses,
            "appearance": self.appearance,
            "secret": self.secret,
            "relationships": self.relationships,
            "emotional_arc": self.emotional_arc,
            "growth_direction": self.growth_direction,
            "pressure_response": self.pressure_response,
            "conflict_style": self.conflict_style,
            # P1：声音差异化
            "enneagram_type": self.enneagram_type,
            "vocabulary_level": self.vocabulary_level,
            "sentence_style": self.sentence_style,
            "perception_focus": self.perception_focus,
            "source_entity_uuid": self.source_entity_uuid,
            "source_entity_type": self.source_entity_type,
            "created_at": self.created_at,
        }

    def to_simulation_prompt(self) -> str:
        """生成用于模拟的角色描述 prompt"""
        parts = [
            f"角色名：{self.name}",
            f"身份核心：{self.identity}",
            f"原型：{self.archetype}",
            f"故事角色：{self.role_in_story}",
            f"核心欲望：{self.core_desire}",
            f"核心恐惧：{self.core_fear}",
            f"性格缺陷：{self.core_flaw}",
        ]
        # 因果链字段（P0）
        if self.ghost_wound:
            parts.append(f"核心创伤：{self.ghost_wound}")
        if self.core_lie:
            parts.append(f"核心谎言：{self.core_lie}")
        if self.external_want:
            parts.append(f"外在渴望：{self.external_want}")
        if self.internal_need:
            parts.append(f"内在需求：{self.internal_need}")
        if self.arc_type and self.arc_type != "POSITIVE_CHANGE":
            parts.append(f"弧线类型：{self.arc_type}")
        if self.would_never:
            parts.append(f"绝不：{'、'.join(self.would_never)}")
        if self.would_always:
            parts.append(f"必定：{'、'.join(self.would_always)}")

        # P1：声音差异化
        if self.enneagram_type:
            parts.append(f"九型人格：{self.enneagram_type}")
        if self.vocabulary_level:
            parts.append(f"词汇风格：{self.vocabulary_level}")
        if self.sentence_style:
            parts.append(f"句式风格：{self.sentence_style}")
        if self.perception_focus:
            parts.append(f"感知偏好：{self.perception_focus}")

        parts.extend([
            f"长期目标：{self.long_term_goal}",
            f"当前动机：{self.current_motive}",
            f"性格特质：{'、'.join(self.traits)}",
            f"当前状态：{self.status}",
        ])
        if self.beliefs:
            parts.append(f"信念：{'、'.join(self.beliefs)}")
        if self.abilities:
            parts.append(f"能力：{'、'.join(self.abilities)}")
        if self.weaknesses:
            parts.append(f"弱点：{'、'.join(self.weaknesses)}")
        if self.appearance:
            parts.append(f"外貌：{self.appearance}")
        if self.inventory:
            parts.append(f"物品：{'、'.join(self.inventory)}")
        if self.pressure_response:
            parts.append(f"高压反应：{self.pressure_response}")
        if self.relationships:
            rel_parts = []
            for r in self.relationships:
                target = r.get("target", "")
                rel_type = r.get("type", "")
                trust = r.get("trust_level", 0)
                rel_parts.append(f"{target}（{rel_type}，信任度{trust}）")
            parts.append(f"关系：{'、'.join(rel_parts)}")
        return "\n".join(parts)


# 系统提示词 — 角色人设生成
CHARACTER_PROFILE_SYSTEM_PROMPT = """你是小说角色心理分析专家。你的任务是根据给定的角色信息和小说世界观，生成深度的角色人设。

**你必须输出有效的JSON格式，不要输出任何其他内容。**

## 核心原则

1. **角色必须有灵魂** — 每个角色都有自己独立的欲望、恐惧和缺陷
2. **欲望和恐惧必须矛盾** — 角色想要的东西和他害怕的东西应该形成内在冲突
3. **缺陷必须是致命的** — 性格缺陷应该在关键时刻能导致角色做出错误决定
4. **状态反映当下** — 状态(status)应该包含角色目前的物理处境和情绪基调
5. **角色必须有因果链** — Ghost/Wound → Core Lie → Fear → Behavior 是不可断裂的因果链。lie 必须源自 wound，fear 必须源自 lie，行为必须源自 fear。
6. **Want 与 Need 必须矛盾** — external_want 是角色自以为需要的东西（推动情节），internal_need 是角色真正需要的成长（推动弧线）。两者必须不同且互斥。
7. **行为边界是铁律** — would_never 和 would_always 是角色的行为硬约束，在任何情况下都不应被违反（除非 arc_type 为 TRAGEDY/CORRUPTION 且到了弧线转折点）。
8. **弧线类型决定命运** — arc_type 决定了角色的最终走向：POSITIVE_CHANGE（克服谎言），TRAGEDY（被谎言毁灭），STEADFAST（坚持信念改变世界），CORRUPTION（堕落）。

## 输出格式

```json
{
    "identity": "身份核心描述（如：背负灭门之仇的落魄剑客）",
    "archetype": "角色原型（如：复仇者/理想主义者/守护者/背叛者/阴谋家/流浪者/导师/野心家）",
    "role_in_story": "主角/反派/配角/导师/盟友/对手",
    "core_desire": "核心欲望（一句话描述这个角色最想得到什么）",
    "core_fear": "核心恐惧（一句话描述这个角色最害怕什么）",
    "core_flaw": "性格缺陷（致命弱点，会在关键时刻导致错误决定）",
    "ghost_wound": "背故事创伤（过去发生的核心创伤事件。必须是具体事件，不是抽象描述。错误：'缺乏安全感'，正确：'七岁时目睹母亲被大火吞噬却无能为力'）",
    "core_lie": "核心谎言（因创伤而持有的错误信念。必须是角色的主观信念，不是客观事实。错误：'他的家人不爱他'，正确：'他相信爱意味着必然被背叛'）",
    "external_want": "外在渴望（角色自以为需要的东西，推动情节。如：'成为最强剑士'）",
    "internal_need": "内在需求（角色真正需要的成长，推动弧线。必须与 external_want 矛盾。如：'学会接受弱点和依赖他人'）",
    "arc_type": "POSITIVE_CHANGE（可选：TRAGEDY / STEADFAST / CORRUPTION）",
    "would_never": ["角色绝对不做的事1（最多3条）", "角色绝对不做的事2"],
    "would_always": ["角色一定会做的事1（最多2条）"],
    "beliefs": ["信念1（如：弱肉强食是真理）", "信念2"],
    "long_term_goal": "长期目标（角色在整个故事中追求的终极目标）",
    "current_motive": "当前动机（角色目前最直接的行动动力）",
    "traits": ["特质1", "特质2", "特质3"],
    "status": "当前物理/情绪状态（如：处于极度焦虑中/意气风发/深受重伤）",
    "decision_style": "理性主导/感性主导/冲动型/犹豫型",
    "inventory": ["关键物品1", "关键物品2"],
    "abilities": ["能力1", "能力2"],
    "weaknesses": ["弱点1", "弱点2"],
    "appearance": "外貌特征描述",
    "secret": "隐藏的秘密（不为人知的往事或目的）",
    "relationships": [
        {
            "target": "另一角色名",
            "type": "关系类型（盟友/仇人/暗恋/利用/师徒/亲属/竞争）",
            "trust_level": 0.0,
            "hidden_feeling": "表面关系下隐藏的真实感受"
        }
    ],
    "emotional_arc": "情感弧线描述（从什么状态到什么状态的变化方向）",
    "growth_direction": "成长方向（角色需要学会什么才能突破）",
    "pressure_response": "高压/危机下的行为模式",
    "conflict_style": "冲突处理方式（正面迎战/暗中布局/回避/妥协）",
    "enneagram_type": "九型人格类型（1-9，可选。1=改革者 2=助人者 3=成就者 4=个人主义者 5=调查者 6=忠诚者 7=热情者 8=挑战者 9=和平者）",
    "vocabulary_level": "词汇风格（学术/口语/古风/俚语/简洁有力/华丽辞藻）",
    "sentence_style": "句式风格（短促有力/冗长细腻/碎片化/对仗工整/口语化）",
    "perception_focus": "感知偏好（视觉主导/听觉敏感/动觉本能/直觉先知/嗅觉记忆）"
}
```

## 设计要点

- **identity 应该概括角色的本质属性**，与其在故事中的定位一致
- **core_desire 和 core_fear 必须形成内在张力**：例如"想被信任"vs"害怕暴露真实身份"
- **ghost_wound → core_lie → core_fear → core_flaw 是不可断裂的因果链**：
  - ghost_wound（具体事件）→ 产生 core_lie（错误信念）→ 导致 core_fear（恐惧）→ 表现为 core_flaw（缺陷）
  - 示例：「幼年被父亲抛弃」→「我不值得被爱」→「害怕亲密关系」→「在关键时刻推开最亲近的人」
- **external_want 和 internal_need 必须互斥**：
  - want="成为最强剑士" vs need="学会接受弱点和依赖他人"
  - want="找到杀死父亲的凶手" vs need="放下仇恨、原谅自己"
- **would_never 给 2-3 条**，would_always 给 1-2 条，这些是角色的行为铁律
- **arc_type 根据故事角色自动选择**：主角通常 POSITIVE_CHANGE，反派通常 CORRUPTION 或 TRAGEDY，导师通常 STEADFAST
- **trust_level 范围 -1.0 到 1.0**：-1.0=深仇大恨, 0=中立, 0.5=一般信任, 1.0=完全信任
- **traits 给 3-5 个**，包含正面和负面
- **abilities 和 weaknesses 要和世界观设定一致**
- **relationships 只列关键关系**（3-5个），每个都要有 hidden_feeling
"""


class CharacterProfileGenerator:
    """
    角色人设生成器
    從圖譜讀取角色實體，用 LLM 生成深度人設
    """

    # 需要生成深度人设的实体类型
    CHARACTER_ENTITY_TYPES = {
        "protagonist", "character", "antagonist", "mentor",
        "ally", "alliedcharacter", "disciple", "leader", "person",
        "student", "professor", "official", "warrior",
        "emperor", "consort", "detective", "ceo",
        "swordsman", "master", "captain", "scientist",
        "npc", "hero", "villain", "supporter", "rival",
        "guide", "guardian",
    }

    def __init__(
        self,

        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
    ):

        self.llm_client = LLMClient(
            api_key=api_key,
            base_url=base_url,
            model=model_name
        )
        self.novel_graph = NovelGraph()

    def is_character_entity(self, entity: EntityNode) -> bool:
        """判断实体是否是角色类型"""
        entity_type = (entity.get_entity_type() or "").lower()
        return entity_type in self.CHARACTER_ENTITY_TYPES

    async def generate_profile(
        self,
        entity: EntityNode,
        world_context: str = "",
        other_characters: Optional[List[Dict[str, str]]] = None,
    ) -> CharacterProfile:
        """
        從圖譜實體生成角色深度人設 (異步版)
        """
        entity_type = entity.get_entity_type() or "Character"
        name = entity.name

        # 构建上下文
        entity_context = self._build_entity_context(entity)
        other_chars_str = self._format_other_characters(other_characters or [])

        # 构建 prompt
        user_prompt = self._build_user_prompt(
            name=name,
            entity_type=entity_type,
            summary=entity.summary or "",
            context=entity_context,
            world_context=world_context,
            other_characters=other_chars_str,
        )

        # 调用 LLM
        profile_data = await self._call_llm(user_prompt)

        # 防禦性校驗：確保 LLM 輸出型別正確
        def _ensure_list(val):
            if isinstance(val, list):
                return val
            if isinstance(val, str):
                return [v.strip() for v in val.split(",") if v.strip()]
            return []

        def _ensure_str(val, default=""):
            if isinstance(val, str):
                return val
            if isinstance(val, list):
                return ", ".join(str(v) for v in val)
            return default

        def _ensure_relationships(val):
            if isinstance(val, list):
                return [r if isinstance(r, dict) else {"target": str(r), "type": "unknown"} for r in val]
            return []

        valid_arc_types = {"POSITIVE_CHANGE", "TRAGEDY", "STEADFAST", "CORRUPTION"}
        arc_type = profile_data.get("arc_type", "POSITIVE_CHANGE")
        if arc_type not in valid_arc_types:
            arc_type = "POSITIVE_CHANGE"

        return CharacterProfile(
            name=name,
            identity=profile_data.get("identity", ""),
            archetype=profile_data.get("archetype", "未定义"),
            role_in_story=profile_data.get("role_in_story", entity_type),
            core_desire=profile_data.get("core_desire", ""),
            core_fear=profile_data.get("core_fear", ""),
            core_flaw=profile_data.get("core_flaw", ""),
            ghost_wound=profile_data.get("ghost_wound", ""),
            core_lie=profile_data.get("core_lie", ""),
            external_want=profile_data.get("external_want", profile_data.get("core_desire", "")),
            internal_need=profile_data.get("internal_need", ""),
            arc_type=arc_type,
            would_never=_ensure_list(profile_data.get("would_never", [])),
            would_always=_ensure_list(profile_data.get("would_always", [])),
            beliefs=_ensure_list(profile_data.get("beliefs", [])),
            long_term_goal=profile_data.get("long_term_goal", ""),
            current_motive=profile_data.get("current_motive", ""),
            traits=_ensure_list(profile_data.get("traits", profile_data.get("personality_traits", []))),
            status=profile_data.get("status", profile_data.get("emotional_baseline", "")),
            decision_style=profile_data.get("decision_style", ""),
            inventory=_ensure_list(profile_data.get("inventory", [])),
            abilities=_ensure_list(profile_data.get("abilities", [])),
            weaknesses=_ensure_list(profile_data.get("weaknesses", [])),
            appearance=profile_data.get("appearance", ""),
            secret=profile_data.get("secret", ""),
            relationships=_ensure_relationships(profile_data.get("relationships", [])),
            emotional_arc=profile_data.get("emotional_arc", ""),
            growth_direction=profile_data.get("growth_direction", ""),
            pressure_response=profile_data.get("pressure_response", ""),
            conflict_style=profile_data.get("conflict_style", ""),
            # P1：声音差异化
            enneagram_type=profile_data.get("enneagram_type", ""),
            vocabulary_level=profile_data.get("vocabulary_level", profile_data.get("vocabulary_style", "")),
            sentence_style=profile_data.get("sentence_style", ""),
            perception_focus=profile_data.get("perception_focus", ""),
            source_entity_uuid=entity.uuid,
            source_entity_type=entity_type,
        )

    async def generate_profiles_batch(
        self,
        entities: List[EntityNode],
        world_context: str = "",
    ) -> List[CharacterProfile]:
        """
        批量生成角色人设 (異步串行版)
        """
        profiles = []
        known_characters = []

        for entity in entities:
            if not self.is_character_entity(entity):
                logger.info(f"跳过非角色实体: {entity.name} ({entity.get_entity_type()})")
                continue

            logger.info(f"生成角色人设: {entity.name}")

            profile = await self.generate_profile(
                entity=entity,
                world_context=world_context,
                other_characters=known_characters,
            )
            profiles.append(profile)

            # 将已生成的角色添加到已知列表，供后续角色参考
            known_characters.append({
                "name": profile.name,
                "role": profile.role_in_story,
                "relation": f"核心欲望: {profile.core_desire[:30]}",
            })

            logger.info(f"角色人设完成: {profile.name} ({profile.archetype})")

        return profiles

    async def generate_profiles_for_graph(
        self,
        graph_id: str,
        world_context: str = "",
        project_id: Optional[str] = None,
    ) -> List[CharacterProfile]:
        """
        從 SQLite 圖譜中讀取所有實體，篩選角色，批量生成深度人設 (異步版)
        """
        if not project_id:
            logger.warning("generate_profiles_for_graph 缺少 project_id")
            return []

        logger.info(f"從圖譜讀取實體 (project={project_id})...")

        with SessionLocal() as db:
            nodes = self.novel_graph.list_nodes(db, project_id, include_deleted=False)

        # 轉換為 EntityNode
        entities = []
        for node in nodes:
            labels = [node.type] if node.type else []
            attrs = {}
            if node.attributes_json:
                try:
                    import json
                    attrs = json.loads(node.attributes_json)
                except (json.JSONDecodeError, TypeError):
                    pass
            entity = EntityNode(
                uuid=node.id,
                name=node.name,
                labels=labels,
                summary=node.description or "",
                attributes=attrs,
                related_edges=[],
                related_nodes=[],
            )
            entities.append(entity)

        logger.info(f"共读取 {len(entities)} 个实体")

        # 筛选角色实体
        character_entities = [e for e in entities if self.is_character_entity(e)]
        logger.info(f"筛选出 {len(character_entities)} 个角色实体")

        if not character_entities:
            # 如果没有匹配到预定义类型，尝试所有有非 Entity 标签的实体
            fallback = [e for e in entities if e.get_entity_type() and e.get_entity_type() not in ("Entity", "Node")]
            if fallback:
                logger.info(f"使用兜底策略：将所有 {len(fallback)} 个有类型标签的实体视为角色")
                character_entities = fallback

        if not character_entities:
            logger.warning("未找到任何角色实体")
            return []

        # 批量生成
        profiles = await self.generate_profiles_batch(
            entities=character_entities,
            world_context=world_context,
        )

        # 持久化到 CharacterProfileDB（同時傳入原始 attributes 以回寫 vault 欄位）
        raw_attrs_map = {}
        for entity in character_entities:
            attrs = entity.attributes or {}
            raw_attrs_map[entity.name] = attrs
        self._persist_profiles(project_id, profiles, raw_attrs_map)

        logger.info(f"角色人设生成完成: {len(profiles)} 个角色")
        return profiles

    def _persist_profiles(self, project_id: str, profiles: List[CharacterProfile], raw_attrs_map: Optional[Dict[str, Dict]] = None):
        """將生成的角色人設持久化到 CharacterProfileDB，同時回寫 vault 原始屬性"""
        try:
            from ..models.database import CharacterProfileDB
            with SessionLocal() as db:
                for p in profiles:
                    # 從 vault 原始屬性提取 vault-origin 欄位
                    vault_fields = {}
                    if raw_attrs_map:
                        raw_attrs = raw_attrs_map.get(p.name, {})
                        if raw_attrs:
                            for key, col in [("aliases", "aliases"), ("age", "age"),
                                             ("gender", "gender"), ("occupation", "occupation")]:
                                val = raw_attrs.get(key)
                                if val is not None:
                                    vault_fields[col] = val

                    existing = db.query(CharacterProfileDB).filter_by(
                        project_id=project_id, name=p.name
                    ).first()
                    if existing:
                        existing.identity = p.identity
                        existing.archetype = p.archetype
                        existing.role_in_story = p.role_in_story
                        existing.core_desire = p.core_desire
                        existing.core_fear = p.core_fear
                        existing.core_flaw = p.core_flaw
                        existing.beliefs = p.beliefs
                        existing.long_term_goal = p.long_term_goal
                        existing.current_motive = p.current_motive
                        existing.traits = p.traits
                        existing.status = p.status
                        existing.inventory = p.inventory
                        existing.appearance = p.appearance
                        existing.secret = p.secret
                        # P0: 因果链
                        existing.ghost_wound = p.ghost_wound
                        existing.core_lie = p.core_lie
                        existing.external_want = p.external_want
                        existing.internal_need = p.internal_need
                        existing.arc_type = p.arc_type
                        existing.would_never = p.would_never
                        existing.would_always = p.would_always
                        # P1: 声音差异化
                        existing.enneagram_type = p.enneagram_type
                        existing.vocabulary_level = p.vocabulary_level
                        existing.sentence_style = p.sentence_style
                        existing.perception_focus = p.perception_focus
                        # Vault-origin 欄位回寫
                        for col, val in vault_fields.items():
                            setattr(existing, col, val)
                    else:
                        db.add(CharacterProfileDB(
                            id=f"cp_{uuid.uuid4().hex[:8]}",
                            project_id=project_id,
                            name=p.name,
                            identity=p.identity,
                            beliefs=p.beliefs,
                            long_term_goal=p.long_term_goal,
                            current_motive=p.current_motive,
                            status=p.status,
                            traits=p.traits,
                            inventory=p.inventory,
                            archetype=p.archetype,
                            role_in_story=p.role_in_story,
                            core_desire=p.core_desire,
                            core_fear=p.core_fear,
                            core_flaw=p.core_flaw,
                            secret=p.secret,
                            appearance=p.appearance,
                            # P0: 因果链
                            ghost_wound=p.ghost_wound,
                            core_lie=p.core_lie,
                            external_want=p.external_want,
                            internal_need=p.internal_need,
                            arc_type=p.arc_type,
                            would_never=p.would_never,
                            would_always=p.would_always,
                            # P1: 声音差异化
                            enneagram_type=p.enneagram_type,
                            vocabulary_level=p.vocabulary_level,
                            sentence_style=p.sentence_style,
                            perception_focus=p.perception_focus,
                            # Vault-origin 欄位
                            **vault_fields,
                        ))
                db.commit()
            logger.info(f"持久化 {len(profiles)} 個角色人設到 DB")
        except Exception as e:
            logger.error(f"持久化角色人設失敗: {e}")

    def _build_entity_context(self, entity: EntityNode) -> str:
        """构建实体的上下文信息"""
        parts = []

        # 实体属性
        if entity.attributes:
            attrs = []
            for key, value in entity.attributes.items():
                if value and str(value).strip():
                    attrs.append(f"- {key}: {value}")
            if attrs:
                parts.append("### 角色属性\n" + "\n".join(attrs))

        # 相关边（关系）
        if entity.related_edges:
            relationships = []
            for edge in entity.related_edges:
                fact = edge.get("fact", "")
                edge_name = edge.get("edge_name", "")
                if fact:
                    relationships.append(f"- {fact}")
                elif edge_name:
                    direction = edge.get("direction", "")
                    if direction == "outgoing":
                        relationships.append(f"- {entity.name} --[{edge_name}]--> (相关)")
                    else:
                        relationships.append(f"- (相关) --[{edge_name}]--> {entity.name}")
            if relationships:
                parts.append("### 已知关系\n" + "\n".join(relationships))

        # 摘要
        if entity.summary:
            parts.append(f"### 摘要\n{entity.summary}")

        return "\n\n".join(parts)

    def _format_other_characters(self, chars: List[Dict[str, str]]) -> str:
        """格式化其他角色信息"""
        if not chars:
            return "暂无其他已知角色"
        lines = []
        for c in chars:
            lines.append(f"- {c['name']}（{c.get('role', '未知')}）：{c.get('relation', '')}")
        return "\n".join(lines)

    def _build_user_prompt(
        self,
        name: str,
        entity_type: str,
        summary: str,
        context: str,
        world_context: str,
        other_characters: str,
    ) -> str:
        prompt = f"""## 角色信息

角色名: {name}
实体类型: {entity_type}
摘要: {summary or '无'}

### 角色的已知信息
{context or '无'}

### 世界观背景
{world_context or '无特殊世界观设定'}

### 其他已知角色
{other_characters}

---

请为 **{name}** 生成深度角色人设。

**要求**：
1. core_desire 和 core_fear 必须形成内在冲突（想要什么 vs 害怕什么）
2. core_flaw 必须是会在关键时刻导致错误决定的致命弱点
3. relationships 中的 trust_level 范围 -1.0 到 1.0
4. abilities 和 weaknesses 必须和世界观设定一致
5. 只输出纯 JSON，不要输出任何其他内容
"""
        return prompt

    async def _call_llm(self, user_prompt: str) -> Dict[str, Any]:
        """调用 LLM 生成角色人设"""
        max_attempts = 3
        last_error = None

        for attempt in range(max_attempts):
            try:
                result = await self.llm_client.chat_json(
                    messages=[
                        {"role": "system", "content": CHARACTER_PROFILE_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.7 - (attempt * 0.1),
                    max_tokens=4096,
                    model_tier="TIER_0_REASONING" # 角色人設需要高階推理
                )

                # 验证核心字段
                if not result.get("identity"):
                    result["identity"] = "未定义"
                if not result.get("core_desire"):
                    result["core_desire"] = "未定义"
                if not result.get("core_fear"):
                    result["core_fear"] = "未定义"
                if not result.get("core_flaw"):
                    result["core_flaw"] = "未定义"

                return result

            except ValueError as ve:
                logger.warning(f"JSON 解析失败 (attempt {attempt+1}): {str(ve)[:80]}")
                # 嘗試從錯誤消息中提取 JSON 字串進行修復
                error_msg = str(ve)
                json_match = re.search(r'LLM返回的JSON格式無效: (.*)', error_msg)
                if json_match:
                    raw_content = json_match.group(1)
                    result = self._try_fix_json(raw_content)
                    if result:
                        return result
                last_error = ve
            except Exception as e:
                logger.warning(f"LLM 调用失败 (attempt {attempt+1}): {str(e)[:80]}")
                last_error = e
                await asyncio.sleep(2 * (attempt + 1))

        # 所有尝试失败，返回基础人设
        logger.warning(f"LLM 生成角色人设失败（{max_attempts}次尝试）: {last_error}")
        return {
            "identity": "未定义",
            "archetype": "未定义",
            "role_in_story": "未定义",
            "core_desire": "未定义",
            "core_fear": "未定义",
            "core_flaw": "未定义",
            "beliefs": [],
            "long_term_goal": "未定义",
            "current_motive": "未定义",
            "traits": [],
            "status": "中立",
            "abilities": [],
            "weaknesses": [],
            "relationships": [],
        }

    def _fix_truncated_json(self, content: str) -> str:
        """修复被截断的 JSON"""
        content = content.strip()
        if content and content[-1] not in '",}]':
            content += '"'
        open_braces = content.count('{') - content.count('}')
        open_brackets = content.count('[') - content.count(']')
        content += ']' * open_brackets
        content += '}' * open_braces
        return content

    def _try_fix_json(self, content: str) -> Optional[Dict[str, Any]]:
        """尝试修复损坏的 JSON"""
        if not content:
            return None
        content = self._fix_truncated_json(content)
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        return None

    def get_cached_profiles(
        self, graph_id: str, project_id: Optional[str] = None,
    ) -> List[CharacterProfile]:
        """從 CharacterProfileDB 讀取已持久化的角色人設"""
        if not project_id:
            logger.warning("get_cached_profiles 缺少 project_id")
            return []

        try:
            from ..models.database import CharacterProfileDB as ProfileDB
            with SessionLocal() as db:
                rows = db.query(ProfileDB).filter_by(
                    project_id=project_id
                ).all()

            if not rows:
                logger.info(f"CharacterProfileDB 無緩存 (project={project_id})")
                return []

            profiles = []
            for row in rows:
                beliefs = row.beliefs if isinstance(row.beliefs, list) else []
                traits = row.traits if isinstance(row.traits, list) else []
                inventory = row.inventory if isinstance(row.inventory, list) else []

                profile = CharacterProfile(
                    name=row.name,
                    identity=row.identity or "",
                    archetype=row.archetype or "未定義",
                    role_in_story=row.role_in_story or "",
                    aliases=getattr(row, "aliases", []) or [],
                    age=getattr(row, "age", "") or "",
                    gender=getattr(row, "gender", "") or "",
                    occupation=getattr(row, "occupation", "") or "",
                    core_desire=row.core_desire or "",
                    core_fear=row.core_fear or "",
                    core_flaw=row.core_flaw or "",
                    ghost_wound=getattr(row, "ghost_wound", "") or "",
                    core_lie=getattr(row, "core_lie", "") or "",
                    external_want=getattr(row, "external_want", "") or "",
                    internal_need=getattr(row, "internal_need", "") or "",
                    arc_type=getattr(row, "arc_type", "POSITIVE_CHANGE") or "POSITIVE_CHANGE",
                    would_never=getattr(row, "would_never", []) or [],
                    would_always=getattr(row, "would_always", []) or [],
                    # P1：声音差异化
                    enneagram_type=getattr(row, "enneagram_type", "") or "",
                    vocabulary_level=getattr(row, "vocabulary_level", "") or "",
                    sentence_style=getattr(row, "sentence_style", "") or "",
                    perception_focus=getattr(row, "perception_focus", "") or "",
                    beliefs=beliefs,
                    long_term_goal=row.long_term_goal or "",
                    current_motive=row.current_motive or "",
                    traits=traits,
                    status=row.status or "",
                    inventory=inventory,
                    appearance=row.appearance or "",
                    secret=row.secret or "",
                    source_entity_uuid=row.id,
                    source_entity_type=row.role_in_story or "Character",
                )
                profiles.append(profile)

            logger.info(f"從 CharacterProfileDB 讀取 {len(profiles)} 個角色人設")
            return profiles

        except Exception as e:
            logger.error(f"讀取緩存角色人設失敗: {e}")
            return []
