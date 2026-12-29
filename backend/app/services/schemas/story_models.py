from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class NarrativeStyle(BaseModel):
    """敘事風格設定"""
    pov: str = Field(default="第三人稱全知視角", description="POV 視角")
    prose: str = Field(default="現代通俗文學", description="文筆風格")
    pacing: str = Field(default="情節與心理描寫並重", description="敘事節奏")
    # --- Phase 3 新增欄位 ---
    era_vocabulary: str = Field(default="", description="時代用語限制：如 '19世紀航海術語'")
    prose_sample: str = Field(default="", description="文風範例（200字），NarrativeAgent 應模仿此風格")
    forbidden_anachronisms: List[str] = Field(default_factory=list, description="禁止使用的時代錯誤詞彙")
    tone_keywords: List[str] = Field(default_factory=list, description="基調關鍵詞：['陰鬱', '諷刺', '希望']")
    format_type: str = Field(default="narrative", description="narrative / diary / letter / interview / oral_history")

class AuthorIntent(BaseModel):
    """作者意图与约束"""
    theme: str
    tone: str
    must_include: List[str] = Field(default_factory=list)
    narrative_style: Optional[NarrativeStyle] = Field(default_factory=NarrativeStyle)

class CharacterIntent(BaseModel):
    """角色意图（不可见层+表现层）"""
    character_name: str
    inner_monologue: str   # 真实心理活动
    action_intent: str     # 表现出来的意图或台词

class StoryScene(BaseModel):
    scene_id: str = ""
    title: str = ""
    location: str = ""
    time_marker: str = ""
    atmosphere: str = ""
    tension_level: float = 0.5
    description: str = ""

class CharacterAction(BaseModel):
    round_num: int
    character_name: str
    action_type: str
    description: str
    dialogue: str = ""
    inner_thought: str = ""
    target_character: str = ""
    emotional_state: str = ""
    outcome: str = ""

class RoundResult(BaseModel):
    round_num: int
    scene: StoryScene = Field(default_factory=StoryScene)
    actions: List[CharacterAction] = Field(default_factory=list)
    narrative_summary: str = ""
    key_developments: List[str] = Field(default_factory=list)
    tension_change: float = 0.0

class StoryTimeline(BaseModel):
    timeline_id: str = ""
    title: str = ""
    world_context: str = ""
    characters: List[dict] = Field(default_factory=list)
    rounds: List[dict] = Field(default_factory=list)
    story_arc: str = ""
    climax_moment: str = ""
    resolution: str = ""
    themes: List[str] = Field(default_factory=list)
    overall_tension_curve: List[float] = Field(default_factory=list)

class Foreshadowing(BaseModel):
    id: str
    description: str
    trigger_condition: str
    is_triggered: bool = False

class ReaderFeedback(BaseModel):
    persona: str = Field(..., description="讀者類型 (如: 邏輯考據黨)")
    score: int = Field(..., description="滿意度打分 0-100")
    comment: str = Field(..., description="精簡的書評或吐槽")
    focus_area: str = Field(..., description="關注點 (如: 節奏, 邏輯, 情感, 文筆)")

# ========== 多時間線架構 Schemas ==========

class ThematicSpine(BaseModel):
    """主題脊梁"""
    primary_theme: str = Field(..., description="主線母題，如: 文明的黑暗森林")
    sub_themes: List[str] = Field(default_factory=list, description="支線主題")

class StorylineConfig(BaseModel):
    """單條時間線配置"""
    title: str
    era: str = ""
    narrative_style: Optional[NarrativeStyle] = None
    active_characters: List[str] = Field(default_factory=list)
    world_context_override: str = ""

class NarrativeBlueprint(BaseModel):
    """宏觀敘事藍圖"""
    structure_type: str = Field(default="LINEAR", description="LINEAR / PARALLEL / NESTED / BRAIDED / CONCEPT_DRIVEN / NESTED_SYMMETRIC / POV_ROTATION / WORLD_AS_ENGINE")
    storylines: List[StorylineConfig] = Field(default_factory=list)
    thematic_spine: Optional[ThematicSpine] = None
    focus_sequence: List[str] = Field(default_factory=list, description="時間線推進順序 (時間線 title 列表)")

class StorylineFocus(BaseModel):
    """NarrativeArchitect 的下一步焦點決策"""
    target_storyline: str = Field(..., description="下一個應推進的時間線 title")
    reasoning: str = ""
    suggested_tension: float = 0.5
    thematic_directive: str = ""
