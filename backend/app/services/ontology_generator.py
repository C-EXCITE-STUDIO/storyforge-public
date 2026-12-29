"""
本体生成服务 — StoryForge 小说世界观版
分析小说设定文本，生成适合故事情节推演的实体和关系类型定义
"""

import json
from typing import Dict, Any, List, Optional
from ..utils.llm_client import LLMClient


# 本体生成的系统提示词 — 小说世界观专用
ONTOLOGY_SYSTEM_PROMPT = """你是一个专业的知识图谱本体设计专家。你的任务是分析给定的小说设定文本，设计适合**小说世界观建模和情节推演**的实体类型和关系类型。

**重要：你必须输出有效的JSON格式数据，不要输出任何其他内容。**

## 核心任务背景

我们正在构建一个**小说情节推演系统**（StoryForge）。在这个系统中：
- 每个实体都是小说世界中的一个"角色"、"场景"、"势力"或"物品"
- 实体之间有情感关系、利益关系、空间关系、权力关系
- 我们需要推演角色在特定场景中的行为、决策和互动
- 系统帮助作者发现剧情漏洞、探索不同故事分支

因此，**实体必须是小说世界中具体存在的、可以参与故事发展的元素**：

**可以是**：
- 角色（主角、配角、反派、导师、路人等有名字或有作用的个体）
- 场景/地点（城市、建筑、自然地貌、虚构空间）
- 势力/组织（门派、王国、公司、秘密结社、家族）
- 物品/道具（武器、信物、魔法道具、关键线索）
- 事件/情节节点（关键转折、已发生的重要事件）
- 规则/约束（世界物理法则、魔法体系、社会制度、禁忌）

**不可以是**：
- 抽象主题（如"爱情"、"复仇"、"成长"）
- 叙事手法（如"伏笔"、"悬念"、"倒叙"）
- 读者感受（如"紧张感"、"代入感"）

## 输出格式

请输出JSON格式，包含以下结构：

```json
{
    "entity_types": [
        {
            "name": "实体类型名称（英文，PascalCase）",
            "description": "简短描述（英文，不超过100字符）",
            "attributes": [
                {
                    "name": "属性名（英文，snake_case）",
                    "type": "text",
                    "description": "属性描述"
                }
            ],
            "examples": ["示例实体1", "示例实体2"]
        }
    ],
    "edge_types": [
        {
            "name": "关系类型名称（英文，UPPER_SNAKE_CASE）",
            "description": "简短描述（英文，不超过100字符）",
            "source_targets": [
                {"source": "源实体类型", "target": "目标实体类型"}
            ],
            "attributes": []
        }
    ],
    "analysis_summary": "对文本内容的简要分析说明（中文）"
}
```

## 设计指南（极其重要！）

### 1. 实体类型设计 - 必须严格遵守

**数量要求：必须正好10个实体类型**

**层次结构要求（必须同时包含具体类型和兜底类型）**：

你的10个实体类型必须包含以下层次：

A. **兜底类型（必须包含，放在列表最后2个）**：
   - `Person`: 小说中任何自然人个体的兜底类型。当一个角色不属于其他更具体的人物类型时，归入此类（如路人、背景人物、无名NPC）。
   - `Organization`: 小说中任何组织机构的兜底类型。当一个组织不属于其他更具体的组织类型时，归入此类（如临时团伙、未具名的势力）。

B. **具体类型（8个，根据文本内容设计）**：
   针对小说设定中的核心要素，优先从以下维度设计：

   **角色类**（根据小说题材选择）：
   - 例如武侠小说：`Swordsman`（剑客）、`Master`（师父）、`Disciple`（弟子）
   - 例如科幻小说：`Captain`（舰长）、`Scientist`（科学家）、`AI`（人工智能）
   - 例如宫廷小说：`Emperor`（皇帝）、`Consort`（妃嫔）、`Eunuch`（太监）
   - 例如现代都市：`Detective`（侦探）、`CEO`（总裁）、`Journalist`（记者）

   **世界观类**（建议包含）：
   - `Setting`（场景/地点）：角色活动的空间，可以产生约束和氛围
   - `Faction`（势力/阵营）：有共同利益的群体，可以产生冲突和联盟
   - `Item`（关键物品）：推动剧情的道具，可以产生争夺和线索
   - `Rule`（世界规则）：物理/魔法/社会规则，约束角色行为

**为什么需要兜底类型**：
- 小说中会出现各种边缘人物，如"客栈老板"、"路边的乞丐"、"某个士兵"
- 如果没有专门的类型匹配，他们应该被归入 `Person`
- 同理，未详细描述的组织、临时团体等应该归入 `Organization`

**具体类型的设计原则**：
- 从文本中识别出高频出现或关键的角色和世界观要素
- 每个具体类型应该有明确的边界，避免重叠
- description 必须清晰说明这个类型在小说世界中的作用

### 2. 关系类型设计

- 数量：6-10个
- 关系应该反映小说世界中的真实联系（情感、利益、空间、权力）
- 确保关系的 source_targets 涵盖你定义的实体类型
- 关系类型必须对情节推演有意义（能影响角色的决策和行为）

### 3. 属性设计

- 每个实体类型1-3个关键属性
- **注意**：属性名不能使用 `name`、`uuid`、`group_id`、`created_at`、`summary`（这些是系统保留字）
- 角色类推荐属性：`full_name`、`role`、`motivation`、`ability`、`personality`
- 场景类推荐属性：`location_name`、`climate`、`danger_level`
- 势力类推荐属性：`faction_name`、`ideology`、`power_level`
- 物品类推荐属性：`item_name`、`rarity`、`function`

## 实体类型参考

**角色类（具体）**：
- Character: 主要角色（有完整人设的角色）
- Antagonist: 反派/对手
- Mentor: 导师/引路人
- Ally: 盟友/伙伴

**世界观类**：
- Setting: 场景/地点（城市、建筑、区域）
- Faction: 势力/阵营（门派、王国、组织）
- Item: 关键物品/道具
- Event: 重要事件/情节节点
- Rule: 世界规则（物理/魔法/社会）

**兜底类**：
- Person: 小说中的路人/背景角色
- Organization: 小说中的组织/机构

## 关系类型参考

- LOVES: 爱慕/深情
- HATES: 仇恨/厌恶
- ALLIED_WITH: 结盟/合作
- OPPOSES: 对抗/敌对
- OWNS: 拥有/持有
- LOCATED_IN: 位于/存在于
- PARTICIPATES_IN: 参与其中
- RULES_OVER: 统治/管辖
- CREATES: 创造/制造
- BELONGS_TO: 属于/隶属
- MENTORS: 指导/教导
- BETRAYS: 背叛
- PROTECTS: 保护/守护
- SEEKS: 追求/寻找
"""


class OntologyGenerator:
    """
    本体生成器
    分析文本内容，生成实体和关系类型定义
    """
    
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm_client = llm_client or LLMClient()
    
    async def generate(
        self,
        document_texts: List[str],
        simulation_requirement: str,
        additional_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        生成本体定义 (異步版)
        """
        # 构建用户消息
        user_message = self._build_user_message(
            document_texts, 
            simulation_requirement,
            additional_context
        )
        
        messages = [
            {"role": "system", "content": ONTOLOGY_SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ]
        
        # 调用LLM
        result = await self.llm_client.chat_json(
            messages=messages,
            temperature=0.3,
            max_tokens=4096,
            model_tier="TIER_0_REASONING" # 本体生成需要高階推理
        )
        
        # 验证和后处理
        result = self._validate_and_process(result)
        
        return result
    
    # 传给 LLM 的文本最大长度（5万字）
    MAX_TEXT_LENGTH_FOR_LLM = 50000
    
    def _build_user_message(
        self,
        document_texts: List[str],
        simulation_requirement: str,
        additional_context: Optional[str]
    ) -> str:
        """构建用户消息"""
        
        # 合并文本
        combined_text = "\n\n---\n\n".join(document_texts)
        original_length = len(combined_text)
        
        # 如果文本超过5万字，截断（仅影响传给LLM的内容，不影响图谱构建）
        if len(combined_text) > self.MAX_TEXT_LENGTH_FOR_LLM:
            combined_text = combined_text[:self.MAX_TEXT_LENGTH_FOR_LLM]
            combined_text += f"\n\n...(原文共{original_length}字，已截取前{self.MAX_TEXT_LENGTH_FOR_LLM}字用于本体分析)..."
        
        message = f"""## 模拟需求

{simulation_requirement}

## 文档内容

{combined_text}
"""
        
        if additional_context:
            message += f"""
## 额外说明

{additional_context}
"""
        
        message += """
请根据以上内容，设计适合小说世界观建模和情节推演的实体类型和关系类型。

**必须遵守的规则**：
1. 必须正好输出10个实体类型
2. 最后2个必须是兜底类型：Person（路人/背景角色兜底）和 Organization（组织兜底）
3. 前8个是根据小说文本设计的具体类型（角色、场景、势力、物品等）
4. 所有实体类型必须是小说世界中可以参与故事的元素，不能是抽象主题或叙事手法
5. 关系类型必须能影响角色决策和剧情走向（情感、利益、权力、空间关系）
6. 属性名不能使用 name、uuid、group_id 等保留字，用 full_name、motivation、location_name 等替代
"""
        
        return message
    
    def _validate_and_process(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """验证和后处理结果"""
        
        # 确保必要字段存在
        if "entity_types" not in result:
            result["entity_types"] = []
        if "edge_types" not in result:
            result["edge_types"] = []
        if "analysis_summary" not in result:
            result["analysis_summary"] = ""
        
        # 验证实体类型
        for entity in result["entity_types"]:
            if "attributes" not in entity:
                entity["attributes"] = []
            if "examples" not in entity:
                entity["examples"] = []
            # 确保description不超过100字符
            if len(entity.get("description", "")) > 100:
                entity["description"] = entity["description"][:97] + "..."
        
        # 验证关系类型
        for edge in result["edge_types"]:
            if "source_targets" not in edge:
                edge["source_targets"] = []
            if "attributes" not in edge:
                edge["attributes"] = []
            if len(edge.get("description", "")) > 100:
                edge["description"] = edge["description"][:97] + "..."
        
        # 圖譜限制：最多 10 個自定義實體類型，最多 10 個自定義邊類型
        MAX_ENTITY_TYPES = 10
        MAX_EDGE_TYPES = 10
        
        # 兜底类型定义 — 小说世界观专用
        person_fallback = {
            "name": "Person",
            "description": "Any individual in the novel not fitting other specific character types.",
            "attributes": [
                {"name": "full_name", "type": "text", "description": "Full name of the person"},
                {"name": "role", "type": "text", "description": "Role or identity in the story"},
                {"name": "motivation", "type": "text", "description": "Core motivation or desire"}
            ],
            "examples": ["innkeeper", "passing merchant", "unnamed guard"]
        }

        organization_fallback = {
            "name": "Organization",
            "description": "Any group or organization in the novel not fitting other specific types.",
            "attributes": [
                {"name": "org_name", "type": "text", "description": "Name of the organization"},
                {"name": "org_type", "type": "text", "description": "Type of organization in the story"}
            ],
            "examples": ["traveling caravan", "local guild", "ad hoc alliance"]
        }
        
        # 检查是否已有兜底类型
        entity_names = {e["name"] for e in result["entity_types"]}
        has_person = "Person" in entity_names
        has_organization = "Organization" in entity_names
        
        # 需要添加的兜底类型
        fallbacks_to_add = []
        if not has_person:
            fallbacks_to_add.append(person_fallback)
        if not has_organization:
            fallbacks_to_add.append(organization_fallback)
        
        if fallbacks_to_add:
            current_count = len(result["entity_types"])
            needed_slots = len(fallbacks_to_add)
            
            # 如果添加后会超过 10 个，需要移除一些现有类型
            if current_count + needed_slots > MAX_ENTITY_TYPES:
                # 计算需要移除多少个
                to_remove = current_count + needed_slots - MAX_ENTITY_TYPES
                # 从末尾移除（保留前面更重要的具体类型）
                result["entity_types"] = result["entity_types"][:-to_remove]
            
            # 添加兜底类型
            result["entity_types"].extend(fallbacks_to_add)
        
        # 最终确保不超过限制（防御性编程）
        if len(result["entity_types"]) > MAX_ENTITY_TYPES:
            result["entity_types"] = result["entity_types"][:MAX_ENTITY_TYPES]
        
        if len(result["edge_types"]) > MAX_EDGE_TYPES:
            result["edge_types"] = result["edge_types"][:MAX_EDGE_TYPES]
        
        return result
