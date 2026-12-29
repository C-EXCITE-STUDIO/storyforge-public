"""
故事分析引擎 — StoryForge 小說世界觀版（SQLite 後端）
分析角色人設 + 世界觀 + 圖譜數據，檢測故事邏輯漏洞、情感斷裂、未解線索
"""

import asyncio
import json
import re
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from openai import OpenAI

from ..config import Config
from ..models.database import SessionLocal
from ..services.novel_graph import NovelGraph
from ..utils.logger import get_logger
from .graph_entity_reader import EntityNode
from .character_profile_generator import CharacterProfile
from ..utils.llm_client import LLMClient

logger = get_logger('storyforge.narrative')


# ─── 数据结构 ───

class IssueSeverity(str, Enum):
    CRITICAL = "critical"   # 致命逻辑矛盾
    WARNING = "warning"     # 可能的问题
    INFO = "info"           # 建议优化


class IssueCategory(str, Enum):
    LOGIC_GAP = "logic_gap"              # 逻辑漏洞
    EMOTIONAL_BREAK = "emotional_break"  # 情感断裂
    UNRESOLVED_THREAD = "unresolved"     # 未解线索
    CHARACTER_CONSISTENCY = "char_consistency"  # 角色行为不一致
    WORLD_RULE_VIOLATION = "world_violation"    # 世界观违反
    MISSING_ELEMENT = "missing_element"  # 缺失元素


@dataclass
class StoryIssue:
    """故事问题"""
    category: IssueCategory
    severity: IssueSeverity
    title: str
    description: str
    involved_entities: List[str] = field(default_factory=list)
    suggestion: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category.value,
            "severity": self.severity.value,
            "title": self.title,
            "description": self.description,
            "involved_entities": self.involved_entities,
            "suggestion": self.suggestion,
        }


@dataclass
class NarrativeAnalysis:
    """故事分析结果"""
    issues: List[StoryIssue] = field(default_factory=list)
    strengths: List[str] = field(default_factory=list)
    overall_score: int = 0          # 0-100 故事健康度
    summary: str = ""
    graph_id: str = ""
    character_count: int = 0
    entity_count: int = 0
    edge_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "issues": [i.to_dict() for i in self.issues],
            "strengths": self.strengths,
            "overall_score": self.overall_score,
            "summary": self.summary,
            "graph_id": self.graph_id,
            "character_count": self.character_count,
            "entity_count": self.entity_count,
            "edge_count": self.edge_count,
            "created_at": self.created_at,
        }


# ─── 系统提示词 ───

NARRATIVE_ANALYSIS_SYSTEM_PROMPT = """你是顶级小说编辑和故事结构分析专家。你的任务是根据给定的角色人设、世界观设定和图谱关系，检测故事中的逻辑漏洞和情感断裂。

**你必须输出有效的JSON格式，不要输出任何其他内容。**

## 分析维度

### 1. 逻辑漏洞 (logic_gap)
- 角色的动机是否和世界观规则矛盾？
- 是否存在"没人知道某事但角色却知道"的信息漏洞？
- 时间线是否合理？
- 因果关系是否完整？

### 2. 情感断裂 (emotional_break)
- 角色之间的信任度和关系类型是否合理？
- 角色的情感反应是否符合其性格设定？
- 是否存在"突然变脸"没有铺垫的情况？

### 3. 未解线索 (unresolved)
- 是否有被引入但未展开的剧情线？
- 角色关系是否有交代但未推进的？

### 4. 角色一致性 (char_consistency)
- 角色的能力是否和世界观设定匹配？
- 角色的决策风格是否与性格特质矛盾？
- 核心缺陷是否在关系中有所体现？

### 5. 世界观违反 (world_violation)
- 角色行为是否违反了世界规则？
- 场景设定是否与世界观冲突？

### 6. 缺失元素 (missing_element)
- 是否有被提及但未详细描述的重要设定？
- 角色的核心能力是否有展现机会？
- 关键道具/场景是否被遗忘？

## 输出格式

请严格按照以下JSON格式输出，不要输出任何其他内容：
```json
{
  "summary": "整体评价（1-2句话）",
  "overall_score": 75,
  "strengths": ["优点1", "优点2"],
  "issues": [
    {
      "category": "logic_gap",
      "severity": "warning",
      "title": "问题标题",
      "description": "具体描述",
      "involved_entities": ["实体名"],
      "suggestion": "修改建议"
    }
  ]
}
```
"""

class NarrativeAnalyzer:
    """
    故事分析引擎
    分析角色人設 + 世界觀 + 圖譜數據，檢測故事問題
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

        self.llm_client = LLMClient(
            api_key=self.api_key,
            base_url=self.base_url,
            model=self.model_name
        )
        self.novel_graph = NovelGraph()

    async def analyze(
        self,
        graph_id: str,
        profiles: Optional[List[CharacterProfile]] = None,
        world_context: str = "",
        project_id: Optional[str] = None,
    ) -> NarrativeAnalysis:
        """
        分析圖譜中的故事問題 (異步版)
        """
        logger.info(f"開始分析圖譜 {graph_id}...")

        # 1. 從圖譜讀取數據
        graph_data = self._read_graph_data(project_id or "")

        # 2. 獲取或生成角色人設
        if not profiles:
            profiles = self._read_cached_profiles(project_id or "")

        # 3. 構建分析上下文
        context = self._build_analysis_context(
            graph_data=graph_data,
            profiles=profiles,
            world_context=world_context,
        )

        # 4. 调用 LLM 分析
        analysis_result = await self._call_llm(context)

        # 5. 构建结果
        issues = []
        for item in analysis_result.get("issues", []):
            try:
                issue = StoryIssue(
                    category=IssueCategory(item.get("category", "logic_gap")),
                    severity=IssueSeverity(item.get("severity", "warning")),
                    title=item.get("title", "未命名问题"),
                    description=item.get("description", ""),
                    involved_entities=item.get("involved_entities", []),
                    suggestion=item.get("suggestion", ""),
                )
                issues.append(issue)
            except ValueError as e:
                logger.warning(f"跳过无效问题: {e}")

        analysis = NarrativeAnalysis(
            issues=issues,
            strengths=analysis_result.get("strengths", []),
            overall_score=min(100, max(0, analysis_result.get("overall_score", 50))),
            summary=analysis_result.get("summary", ""),
            graph_id=graph_id,
            character_count=len(profiles),
            entity_count=graph_data.get("total_entities", 0),
            edge_count=graph_data.get("total_edges", 0),
        )

        logger.info(f"分析完成: {len(issues)} 个问题, 评分 {analysis.overall_score}")
        return analysis

    def _read_graph_data(self, project_id: str) -> Dict[str, Any]:
        """從 SQLite 圖譜讀取實體和邊"""
        if not project_id:
            return {"entities": [], "edges": [], "total_entities": 0, "total_edges": 0}

        with SessionLocal() as db:
            snapshot = self.novel_graph.get_graph_snapshot(db, project_id)

        entities = []
        for n in snapshot.get("nodes", []):
            entities.append({
                "name": n.get("name", ""),
                "type": n.get("type", ""),
                "summary": n.get("description", ""),
                "attributes": n.get("attributes", {}),
            })

        edges = []
        for e in snapshot.get("edges", []):
            edges.append({
                "source": e.get("source_node_name", ""),
                "target": e.get("target_node_name", ""),
                "relationship": e.get("relationship", ""),
                "fact": e.get("description", ""),
            })

        return {
            "entities": entities,
            "edges": edges,
            "total_entities": len(entities),
            "total_edges": len(edges),
        }

    def _read_cached_profiles(self, project_id: str) -> List[CharacterProfile]:
        """從 SQLite 圖譜恢復已緩存的角色人設"""
        from .character_profile_generator import CharacterProfileGenerator

        generator = CharacterProfileGenerator(
            api_key=self.api_key,
            base_url=self.base_url,
            model_name=self.model_name,
        )
        return generator.get_cached_profiles(graph_id="", project_id=project_id)

    def _build_analysis_context(
        self,
        graph_data: Dict[str, Any],
        profiles: List[CharacterProfile],
        world_context: str,
    ) -> str:
        """构建 LLM 分析所需的上下文"""
        parts = []

        # 世界观
        if world_context:
            parts.append(f"## 世界观设定\n{world_context}")
        else:
            parts.append("## 世界观设定\n（未提供，请从角色和关系中推断）")

        # 角色人设
        if profiles:
            chars = []
            for p in profiles:
                char_info = [
                    f"### {p.name}（{p.role_in_story} — {p.archetype}）",
                    f"- 核心欲望：{p.core_desire}",
                    f"- 核心恐惧：{p.core_fear}",
                    f"- 性格缺陷：{p.core_flaw}",
                    f"- 信念：{'、'.join(p.beliefs)}",
                    f"- 狀態：{p.status}",
                    f"- 特質：{'、'.join(p.traits)}",
                ]
                if p.abilities:
                    char_info.append(f"- 能力：{'、'.join(p.abilities)}")
                if p.weaknesses:
                    char_info.append(f"- 弱点：{'、'.join(p.weaknesses)}")
                if p.pressure_response:
                    char_info.append(f"- 高压反应：{p.pressure_response}")
                if p.conflict_style:
                    char_info.append(f"- 冲突方式：{p.conflict_style}")
                if p.emotional_arc:
                    char_info.append(f"- 情感弧线：{p.emotional_arc}")
                if p.growth_direction:
                    char_info.append(f"- 成长方向：{p.growth_direction}")
                if p.relationships:
                    rel_parts = []
                    for r in p.relationships:
                        rel_parts.append(
                            f"  - {r.get('target', '')}（{r.get('type', '')}，"
                            f"信任度{r.get('trust_level', 0)}，"
                            f"隐藏感受：{r.get('hidden_feeling', '')}）"
                        )
                    char_info.append("- 关系：\n" + "\n".join(rel_parts))
                chars.append("\n".join(char_info))
            parts.append("## 角色人设\n" + "\n\n".join(chars))
        else:
            parts.append("## 角色人设\n（未生成角色人设）")

        # 图谱实体
        if graph_data.get("entities"):
            entity_lines = []
            for e in graph_data["entities"]:
                attrs_str = ""
                if e.get("attributes"):
                    attrs_str = "，".join(f"{k}={v}" for k, v in e["attributes"].items() if v)
                summary = e.get("summary", "")
                line = f"- {e['name']}（{e['type']}）"
                if attrs_str:
                    line += f"：{attrs_str}"
                if summary:
                    line += f"\n  摘要：{summary}"
                entity_lines.append(line)
            parts.append("## 图谱实体\n" + "\n".join(entity_lines))

        # 图谱关系
        if graph_data.get("edges"):
            edge_lines = []
            for e in graph_data["edges"]:
                fact = e.get("fact", "") or e.get("relationship", "")
                if fact:
                    edge_lines.append(f"- {fact}")
            if edge_lines:
                parts.append("## 已知关系\n" + "\n".join(edge_lines))

        return "\n\n".join(parts)

    def _build_user_prompt(self, context: str) -> str:
        return f"""{context}

---

请分析以上故事设定，检测所有可能的故事问题。

**要求**：
1. 仔细检查逻辑漏洞、情感断裂、未解线索、角色一致性、世界观违反、缺失元素
2. 每个问题都要具体到角色名和具体场景
3. 严重程度评估要准确（critical 仅用于致命矛盾）
4. 建议必须可操作
5. 只输出纯 JSON，不要输出任何其他内容
"""

    async def _call_llm(self, context: str) -> Dict[str, Any]:
        """调用 LLM 分析故事"""
        max_attempts = 3
        user_prompt = self._build_user_prompt(context)

        for attempt in range(max_attempts):
            try:
                result = await self.llm_client.chat_json(
                    messages=[
                        {"role": "system", "content": NARRATIVE_ANALYSIS_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.5 - (attempt * 0.1),
                    max_tokens=4096,
                    model_tier="TIER_0_REASONING" # 故事分析需要高階推理
                )
                
                # 驗證基本結構
                if "issues" not in result:
                    result["issues"] = []
                if "strengths" not in result:
                    result["strengths"] = []
                if "overall_score" not in result:
                    result["overall_score"] = 50
                if "summary" not in result:
                    result["summary"] = ""

                return result

            except Exception as e:
                logger.warning(f"LLM 调用失败 (attempt {attempt+1}): {str(e)[:80]}")
                await asyncio.sleep(1 * (attempt + 1))

        logger.warning(f"故事分析失敗（{max_attempts}次嘗試）")
        return {
            "issues": [],
            "strengths": [],
            "overall_score": 0,
            "summary": "分析失敗",
        }
