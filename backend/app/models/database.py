import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, Integer, String, Text, Float, Boolean, JSON, ForeignKey, DateTime, Index, event
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from sqlalchemy.orm import Session


def utc_now():
    """timezone-aware UTC timestamp (replaces deprecated datetime.utcnow)"""
    return datetime.now(timezone.utc)


# 配置数据库路径 (默认在 backend 目录下)
DB_PATH = os.environ.get('DB_PATH', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'storyforge.db'))
engine = create_engine(f'sqlite:///{DB_PATH}', echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ================= 数据库表定义 =================

class StoryProjectDB(Base):
    __tablename__ = 'story_projects'
    
    id = Column(String(50), primary_key=True)
    name = Column(String(255), nullable=False)
    global_world_rules = Column(Text, nullable=False)
    mode = Column(String(50), default="sandbox") # sandbox or outline
    status = Column(String(50), default="CREATED")
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    scenes = relationship("SceneNodeDB", back_populates="project", cascade="all, delete-orphan")
    characters = relationship("CharacterProfileDB", back_populates="project", cascade="all, delete-orphan")
    world_states = relationship("WorldStateDB", back_populates="project", cascade="all, delete-orphan")
    relationships = relationship("CharacterRelationshipDB", back_populates="project", cascade="all, delete-orphan")
    props = relationship("StoryPropDB", back_populates="project", cascade="all, delete-orphan")
    laws = relationship("WorldLawDB", back_populates="project", cascade="all, delete-orphan")
    locations = relationship("LocationDB", back_populates="project", cascade="all, delete-orphan")
    factions = relationship("FactionDB", back_populates="project", cascade="all, delete-orphan")
    events = relationship("EventDB", back_populates="project", cascade="all, delete-orphan")
    chapters = relationship("ChapterDB", back_populates="project", cascade="all, delete-orphan")
    graph_nodes = relationship("GraphNodeDB", back_populates="project", cascade="all, delete-orphan")
    graph_edges = relationship("GraphEdgeDB", back_populates="project", cascade="all, delete-orphan")
    graph_events = relationship("GraphEventDB", back_populates="project", cascade="all, delete-orphan")
    vault_files = relationship("VaultFileDB", back_populates="project", cascade="all, delete-orphan")

    vault_path = Column(String, nullable=True)  # Obsidian vault 根目錄絕對路徑

    # --- 研究圖譜 (ResearchGraph) ---
    research_nodes = relationship("ResearchNodeDB", back_populates="project", cascade="all")
    research_edges = relationship("ResearchEdgeDB", back_populates="project", cascade="all")

class CharacterRelationshipDB(Base):
    """关系网模型：记录角色间的动态情感数值"""
    __tablename__ = 'character_relationships'
    __table_args__ = (Index('ix_char_rel_project_pair', 'project_id', 'source_character_id', 'target_character_id'),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    source_character_id = Column(String(50), nullable=False) # 谁对...
    target_character_id = Column(String(50), nullable=False) # ...谁

    trust = Column(Integer, default=50)      # 信任度 0-100
    fear = Column(Integer, default=0)        # 恐惧度 0-100
    affection = Column(Integer, default=0)   # 亲密度 0-100

    # --- v0.1-draft Vault 對齊擴展 ---
    relationship_type = Column(String(50), nullable=True)    # ally/enemy/mentor/lover/rival/family/stranger
    power_balance = Column(Float, nullable=True)             # 0-1 (0=A支配, 0.5=平等, 1=B支配)
    history = Column(Text, nullable=True)                    # 關係起源故事
    current_state = Column(Text, nullable=True)              # 當前狀態描述

    last_updated_scene_id = Column(String(50), nullable=True)
    project = relationship("StoryProjectDB", back_populates="relationships")

class StoryPropDB(Base):
    """伏笔/道具追踪器 (Chekhov's Gun)"""
    __tablename__ = 'story_props'
    __table_args__ = (Index('ix_story_props_project_name', 'project_id', 'name'),)
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    
    current_owner = Column(String(100), nullable=True) # 当前持有者或位置
    foreshadow_depth = Column(Integer, default=0)      # 挂起章数
    is_resolved = Column(Integer, default=0)   # 0: 活跃伏笔, 1: 已回收

    # --- v0.1-draft Vault 對齊擴展 ---
    origin = Column(Text, nullable=True)                  # 道具來源/起源
    previous_owners = Column(JSON, nullable=True)         # 歷任持有者 ID 列表
    plant_chapter = Column(String(50), nullable=True)     # 伏筆埋設章節
    payoff_chapter = Column(String(50), nullable=True)    # 伏筆揭曉章節
    narrative_function = Column(String(50), nullable=True) # chekhov_gun/macguffin/red_herring/symbol

    project = relationship("StoryProjectDB", back_populates="props")

class WorldLawDB(Base):
    """世界公理：LLM 必须强制遵守的物理/逻辑死律"""
    __tablename__ = 'world_laws'

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    law_name = Column(String(100), nullable=False)
    content = Column(Text, nullable=False) # 法律内容
    punishment = Column(Text, nullable=True) # 违背的后果

    # --- v0.1-draft Vault 對齊擴展 ---
    category = Column(String(50), nullable=True)        # physics/magic/social/psychological/temporal/spatial
    scope = Column(String(30), nullable=True)            # global/regional/personal
    status = Column(String(30), default='active')        # active/suspended/unknown
    narrative_impact = Column(Text, nullable=True)       # 對故事走向的影響描述

    project = relationship("StoryProjectDB", back_populates="laws")

class LocationDB(Base):
    __tablename__ = 'locations'
    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    name = Column(String(100), nullable=False)
    parent_id = Column(String(50), nullable=True)
    location_type = Column(String(50))
    description = Column(Text)
    tags = Column(JSON)

    # --- v0.1-draft Vault 對齊擴展 ---
    atmosphere = Column(Text, nullable=True)                    # 氛圍/感官特徵
    narrative_function = Column(String(50), nullable=True)      # 敘事功能 (setting/conflict_zone/sanctuary/threshold/liminal)
    status = Column(String(30), default='active')               # active/destroyed/transformed/unknown
    associated_events = Column(JSON, nullable=True)             # 關聯事件 ID 列表
    associated_characters = Column(JSON, nullable=True)         # 常駐角色 ID 列表

    project = relationship("StoryProjectDB", back_populates="locations")

class FactionDB(Base):
    __tablename__ = 'factions'
    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    name = Column(String(100), nullable=False)
    ideology = Column(Text)
    goals = Column(JSON)
    allies = Column(JSON) # 存儲 ID 列表
    enemies = Column(JSON)
    
    # --- Phase 3 文明級擴展 ---
    tech_level = Column(String(100))                # 技術水平
    strategic_tendency = Column(String(50))          # 戰略傾向
    resources = Column(JSON)                         # 資源儲備
    foreign_policy = Column(Text)                    # 對外政策
    threat_assessment = Column(JSON)                 # 對其他文明的威脅評估
    is_civilization = Column(Boolean, default=False) # 是否為文明級實體

    # --- v0.1-draft Vault 對齊擴展 ---
    structure = Column(String(50), nullable=True)       # hierarchical/decentralized/cellular/meritocratic
    members = Column(JSON, nullable=True)               # 成員角色 ID 列表
    territory = Column(String(100), nullable=True)      # 勢力範圍（Location ref）
    faction_status = Column(String(30), default='active')  # active/dissolved/underground/unknown

    project = relationship("StoryProjectDB", back_populates="factions")

class EventDB(Base):
    __tablename__ = 'events'
    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    title = Column(String(200), nullable=False)
    event_time = Column(String(100))
    location_id = Column(String(50), ForeignKey('locations.id'))
    description = Column(Text)
    consequences = Column(JSON)

    # --- 高階敘事預留 ---
    world_line_id = Column(String(50), default="main")
    cycle_index = Column(Integer, default=0)
    causal_weight = Column(Integer, default=1) # 因果權重

    # --- v0.1-draft Vault 對齊擴展 ---
    participants = Column(JSON, nullable=True)             # 參與角色 ID 列表
    trigger = Column(Text, nullable=True)                  # 觸發原因
    status = Column(String(30), default='planned')         # planned/happened/prevented/retconned

    project = relationship("StoryProjectDB", back_populates="events")

class CharacterProfileDB(Base):
    __tablename__ = 'character_profiles'
    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    name = Column(String(100), nullable=False)
    identity = Column(Text, nullable=False)    # 原 base_identity
    beliefs = Column(JSON, nullable=False)
    long_term_goal = Column(Text, nullable=False)
    current_motive = Column(Text, nullable=True)
    status = Column(Text, nullable=True)       # 原 current_status
    traits = Column(JSON, nullable=True)       # 原 dynamic_traits
    inventory = Column(JSON, nullable=True)
    
    # --- 新增 Schema 對齊欄位 ---
    archetype = Column(String(50))
    role_in_story = Column(String(50))
    core_desire = Column(Text)
    core_fear = Column(Text)
    core_flaw = Column(Text)
    secret = Column(Text)
    appearance = Column(Text)
    faction_id = Column(String(50), ForeignKey('factions.id'), nullable=True)
    location_id = Column(String(50), ForeignKey('locations.id'), nullable=True)
    
    # --- 高階敘事預留 ---
    meta_knowledge = Column(JSON, nullable=True) # 跨循環記憶
    perceptions = Column(JSON, nullable=True)    # 主觀感知矩陣

    # --- P0：專業寫作方法論因果鏈欄位 ---
    ghost_wound = Column(Text, nullable=True)       # 背故事創傷（Ghost/Wound）
    core_lie = Column(Text, nullable=True)          # 核心謊言（因創傷持有的錯誤信念）
    external_want = Column(Text, nullable=True)     # 外在渴望（推動情節）
    internal_need = Column(Text, nullable=True)     # 內在需求（推動弧線）
    arc_type = Column(String(30), default="POSITIVE_CHANGE")  # 弧線類型
    would_never = Column(JSON, nullable=True)       # 行為硬約束：絕不做
    would_always = Column(JSON, nullable=True)      # 行為硬約束：一定做

    # --- P1：聲音差異化欄位 ---
    enneagram_type = Column(String(10), nullable=True)       # 九型人格類型（1-9）
    vocabulary_level = Column(String(50), nullable=True)     # 詞彙風格
    sentence_style = Column(String(50), nullable=True)       # 句式風格
    perception_focus = Column(String(50), nullable=True)     # 感知偏好

    # --- v0.1-draft Vault 基本描述對齊 ---
    aliases = Column(JSON, nullable=True)        # 別名/代號列表
    age = Column(String(50), nullable=True)      # 年齡（可為「未知」）
    gender = Column(String(30), nullable=True)   # 性別
    occupation = Column(String(100), nullable=True)  # 職業/身份

    __table_args__ = (
        Index('ix_character_profiles_project_name', 'project_id', 'name', unique=True),
    )

    project = relationship("StoryProjectDB", back_populates="characters")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "identity": self.identity or "",
            "beliefs": self.beliefs or [],
            "long_term_goal": self.long_term_goal or "",
            "current_motive": self.current_motive,
            "status": self.status or "active",
            "traits": self.traits or [],
            "inventory": self.inventory or [],
            "archetype": self.archetype,
            "role_in_story": self.role_in_story,
            "core_desire": self.core_desire,
            "core_fear": self.core_fear,
            "core_flaw": self.core_flaw,
            "secret": self.secret,
            "appearance": self.appearance,
            "faction_id": self.faction_id,
            "location_id": self.location_id,
            "meta_knowledge": self.meta_knowledge,
            "perceptions": self.perceptions,
            "ghost_wound": self.ghost_wound,
            "core_lie": self.core_lie,
            "external_want": self.external_want,
            "internal_need": self.internal_need,
            "arc_type": self.arc_type,
            "would_never": self.would_never or [],
            "would_always": self.would_always or [],
            "enneagram_type": self.enneagram_type,
            "vocabulary_level": self.vocabulary_level,
            "sentence_style": self.sentence_style,
            "perception_focus": self.perception_focus,
            "aliases": self.aliases or [],
            "age": self.age,
            "gender": self.gender,
            "occupation": self.occupation,
        }

class WorldStateDB(Base):
    __tablename__ = 'world_states'
    __table_args__ = (Index('ix_world_states_project_key', 'project_id', 'key'),)
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'))
    key = Column(String(255), nullable=False)       # 例如 "酒馆状态", "教皇对亚瑟的信任度"
    value = Column(Text, nullable=False)            # 例如 "已被烧毁", "极度怀疑"
    last_updated_scene_id = Column(String(50), nullable=True) # 记录是在哪个场景被改变的
    
    project = relationship("StoryProjectDB", back_populates="world_states")

class SceneNodeDB(Base):
    __tablename__ = 'scene_nodes'

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=True) # 允许为Null兼容旧逻辑
    base_context = Column(Text, nullable=False)
    author_intent = Column(JSON, nullable=False)  # 存储 {theme, tone, must_include}
    resolution_result = Column(Text, nullable=True)
    final_content = Column(Text, nullable=True)
    status = Column(String(20), default="WAITING_FOR_REVIEW") # INIT, RESOLVED, WAITING_FOR_REVIEW, COMPLETED
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    # 关联关系
    project = relationship("StoryProjectDB", back_populates="scenes")
    character_intents = relationship("CharacterIntentDB", back_populates="scene", cascade="all, delete-orphan")
    iterations = relationship("IterationTraceDB", back_populates="scene", cascade="all, delete-orphan")

class CharacterIntentDB(Base):
    __tablename__ = 'character_intents'

    id = Column(Integer, primary_key=True, autoincrement=True)
    scene_id = Column(String(50), ForeignKey('scene_nodes.id'))
    character_name = Column(String(100), nullable=False)
    inner_monologue = Column(Text, nullable=True)
    action_intent = Column(Text, nullable=True)

    scene = relationship("SceneNodeDB", back_populates="character_intents")

class IterationTraceDB(Base):
    __tablename__ = 'iteration_traces'

    id = Column(Integer, primary_key=True, autoincrement=True)
    scene_id = Column(String(50), ForeignKey('scene_nodes.id'))
    iteration_round = Column(Integer, nullable=False)
    draft_content = Column(Text, nullable=False)
    self_critique = Column(Text, nullable=True)
    alignment_score = Column(Integer, nullable=True)
    human_feedback = Column(Text, nullable=True) # 记录人类作者的额外干预意见
    created_at = Column(DateTime, default=utc_now)

    scene = relationship("SceneNodeDB", back_populates="iterations")

class TimelineClockDB(Base):
    """時間系統：記錄不同時間線的相對時間流逝和紀元技術水平"""
    __tablename__ = 'timeline_clocks'
    __table_args__ = (Index('ix_timeline_clock_lookup', 'session_id', 'storyline_id'),)

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=False)
    
    current_year = Column(Integer, default=2024)
    time_scale = Column(Float, default=1.0)        # 時間流速 (相對於基準線)
    era = Column(String(100), nullable=True)       # 危機紀元 / 威懾紀元 等
    tech_level = Column(String(200), nullable=True) # 技術水平描述
    
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

class SimulationSessionDB(Base):
    """模擬會話 — 存儲互動式敘事模擬的完整狀態"""
    __tablename__ = 'simulation_sessions'

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=True)
    graph_id = Column(String(50), nullable=True)
    scenario_config = Column(Text, nullable=True)          # JSON: LLM 生成的場景配置
    rounds_config = Column(Text, nullable=True)            # JSON: 輪次配置列表
    profiles = Column(Text, nullable=True)                 # JSON: 角色配置檔列表（重建會話時需要）
    world_context = Column(Text, nullable=True)            # 世界觀背景
    story_premise = Column(Text, nullable=True)            # 故事前提
    total_rounds = Column(Integer, default=0)
    current_round_index = Column(Integer, default=0)
    tension_curve = Column(Text, nullable=True)            # JSON: 張力曲線
    current_context = Column(Text, nullable=True)          # 累積敘事上下文
    initial_foreshadowings = Column(Text, nullable=True)   # JSON: 初始伏筆
    narrative_style = Column(JSON, nullable=True)          # JSON: 全局預設敘事風格 {pov, prose, pacing}
    narrative_structure = Column(String(20), default='LINEAR')  # LINEAR / PARALLEL / NESTED / BRAIDED
    thematic_spine = Column(JSON, nullable=True)           # JSON: {primary_theme, sub_themes, checkpoints}
    structure_state = Column(JSON, nullable=True)          # JSON: 確定性結構狀態機（NESTED_SYMMETRIC 堆疊等）
    status = Column(String(20), default='CONFIGURING')     # CONFIGURING / RUNNING / COMPLETED / FAILED / STALE
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    rounds = relationship("SimulationRoundDB", back_populates="session", cascade="all, delete-orphan",
                          order_by="SimulationRoundDB.round_num")
    foreshadowings = relationship("ForeshadowingDB", back_populates="session", cascade="all, delete-orphan")
    storylines = relationship("StorylineDB", back_populates="session", cascade="all, delete-orphan",
                              order_by="StorylineDB.sort_order")

class SimulationRoundDB(Base):
    """模擬輪次結果"""
    __tablename__ = 'simulation_rounds'
    __table_args__ = (Index('ix_simulation_rounds_session_id', 'session_id'),)

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    round_num = Column(Integer, nullable=False)
    scene_config = Column(Text, nullable=True)             # JSON: 場景配置
    actions = Column(Text, nullable=True)                  # JSON: 角色行動列表
    narrative_summary = Column(Text, nullable=True)        # 本輪敘事
    key_developments = Column(Text, nullable=True)         # JSON: 關鍵發展
    tension_change = Column(Float, default=0.0)
    created_at = Column(DateTime, default=utc_now)

    session = relationship("SimulationSessionDB", back_populates="rounds")

class ForeshadowingDB(Base):
    """伏筆追蹤"""
    __tablename__ = 'foreshadowings'
    __table_args__ = (Index('ix_foreshadowings_session_untriggered', 'session_id', 'is_triggered'),)
    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    description = Column(Text, nullable=False)
    trigger_condition = Column(Text, nullable=True)
    is_triggered = Column(Boolean, default=False)
    triggered_at_round = Column(Integer, nullable=True)

    session = relationship("SimulationSessionDB", back_populates="foreshadowings")

# ================= 多時間線架構 (Multi-Timeline) =================

class StorylineDB(Base):
    """時間線：一個 Session 可包含多條平行時間線"""
    __tablename__ = 'storylines'
    __table_args__ = (Index('ix_storylines_session', 'session_id'),)

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    title = Column(String(255), nullable=False)           # 如 "紅岸基地線" / "1849太平洋日誌"
    era = Column(String(100), nullable=True)              # 時代標籤: "1967-文革", "2144-反烏托邦"
    sort_order = Column(Integer, default=0)               # 敘事結構中的排序
    narrative_style = Column(JSON, nullable=True)         # 本條線專屬風格 {pov, prose, pacing}
    active_characters = Column(JSON, nullable=True)       # 本線涉及的角色名列表
    world_context_override = Column(Text, nullable=True)  # 本線專有的世界觀補充
    current_round_index = Column(Integer, default=0)
    status = Column(String(20), default='ACTIVE')         # ACTIVE / CANON / SIMULATION / DISCARDED / COMPLETED
    created_at = Column(DateTime, default=utc_now)

    session = relationship("SimulationSessionDB", back_populates="storylines")
    rounds = relationship("StorylineRoundDB", back_populates="storyline", cascade="all, delete-orphan",
                          order_by="StorylineRoundDB.round_num")

class StorylineRoundDB(Base):
    """時間線輪次結果（取代 SimulationRoundDB 用於多線模式）"""
    __tablename__ = 'storyline_rounds'
    __table_args__ = (Index('ix_storyline_rounds_storyline', 'storyline_id'),)

    id = Column(String(50), primary_key=True)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=False)
    round_num = Column(Integer, nullable=False)
    scene_config = Column(Text, nullable=True)
    actions = Column(Text, nullable=True)
    narrative_summary = Column(Text, nullable=True)
    key_developments = Column(Text, nullable=True)
    tension_change = Column(Float, default=0.0)
    thematic_coverage = Column(JSON, nullable=True)       # 本輪主題覆蓋度 {"黑暗森林": 0.8, "道德困境": 0.3}
    created_at = Column(DateTime, default=utc_now)

    storyline = relationship("StorylineDB", back_populates="rounds")

class StorylineInterlinkDB(Base):
    """跨時間線因果鏈結：A 線事件觸發 B 線伏筆"""
    __tablename__ = 'storyline_interlinks'
    __table_args__ = (Index('ix_interlinks_session', 'session_id'),)

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    source_storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=False)
    target_storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=False)
    link_type = Column(String(50), nullable=False)        # CAUSAL / THEMATIC_ECHO / OBJECT_TRANSFER / REINCARNATION
    description = Column(Text, nullable=False)            # "雲圖六重奏樂譜從1931線傳遞至1975線"
    trigger_condition = Column(Text, nullable=True)       # 何時觸發
    is_activated = Column(Boolean, default=False)
    activated_at_round = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utc_now)

class CharacterLifecycleDB(Base):
    """角色生命週期：允許同一角色在不同時間線/時代中擁有不同狀態"""
    __tablename__ = 'character_lifecycles'
    __table_args__ = (Index('ix_char_lifecycle_session_name', 'session_id', 'character_name'),)

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=False)
    character_name = Column(String(100), nullable=False)
    soul_signature = Column(String(100), nullable=True)   # 靈魂簽名（雲圖胎記），同一靈魂跨線共享
    age_phase = Column(String(50), nullable=True)         # "青年", "中年", "老年"
    era_identity = Column(Text, nullable=True)            # 在本時代的身份描述
    status = Column(Text, nullable=True)
    beliefs = Column(JSON, nullable=True)
    current_motive = Column(Text, nullable=True)
    traits = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

class ThematicCheckpointDB(Base):
    """主題脊梁檢查點：追蹤各時間線的主題覆蓋"""
    __tablename__ = 'thematic_checkpoints'
    __table_args__ = (Index('ix_thematic_cp_session', 'session_id'),)

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=True)  # NULL = 全局
    theme_name = Column(String(200), nullable=False)
    coverage_score = Column(Float, default=0.0)           # 0.0-1.0
    last_evaluated_round = Column(Integer, default=0)
    notes = Column(Text, nullable=True)                   # LLM 的主題分析備註
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

class SimulationEventDB(Base):
    """不可變的事件記錄 (Event Sourcing)"""
    __tablename__ = 'simulation_events'
    __table_args__ = (
        Index('ix_simulation_events_session_type', 'session_id', 'event_type'),
        Index('ix_simulation_events_session_tier', 'session_id', 'tier'),
    )

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=True)  # NULL = 全局事件
    event_type = Column(String(50), nullable=False)
    narrative_time_delta = Column(Integer, default=0)
    content = Column(Text, nullable=False)
    details = Column(JSON, nullable=True)
    tier = Column(String(20), default="DELTA")
    created_at = Column(DateTime, default=utc_now)

    # 模擬會話可通過反向引用獲取所有事件


# ================= 小説大腦 v2 知識圖譜表 =================

class ChapterDB(Base):
    """章節管理：逐章上傳，增量處理"""
    __tablename__ = 'chapters'
    __table_args__ = (Index('ix_chapters_project_num', 'project_id', 'chapter_num', unique=True),)

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    chapter_num = Column(Integer, nullable=False)
    raw_text = Column(Text, nullable=False)
    status = Column(String(20), default="uploaded")  # uploaded/extracting/ner_done/graph_updated/failed
    error_message = Column(Text, nullable=True)
    ner_result_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    project = relationship("StoryProjectDB", back_populates="chapters")

class GraphNodeDB(Base):
    """知識圖譜節點（實體）"""
    __tablename__ = 'graph_nodes'
    __table_args__ = (
        Index('ix_graph_nodes_project_type', 'project_id', 'type'),
        Index('ix_graph_nodes_project_name', 'project_id', 'name'),
    )

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    name = Column(String(255), nullable=False)
    type = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    attributes_json = Column(Text, nullable=True)
    first_seen_chapter = Column(Integer, nullable=True)
    last_seen_chapter = Column(Integer, nullable=True)
    confidence = Column(Float, default=1.0)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    project = relationship("StoryProjectDB", back_populates="graph_nodes")
    source_edges = relationship("GraphEdgeDB", back_populates="source_node",
                                foreign_keys="GraphEdgeDB.source_node_id")
    target_edges = relationship("GraphEdgeDB", back_populates="target_node",
                                foreign_keys="GraphEdgeDB.target_node_id")

class GraphEdgeDB(Base):
    """知識圖譜邊（關係）"""
    __tablename__ = 'graph_edges'
    __table_args__ = (
        Index('ix_graph_edges_project_type', 'project_id', 'relationship_type'),
        Index('ix_graph_edges_source', 'source_node_id'),
        Index('ix_graph_edges_target', 'target_node_id'),
    )

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    source_node_id = Column(String(50), ForeignKey('graph_nodes.id'), nullable=False)
    target_node_id = Column(String(50), ForeignKey('graph_nodes.id'), nullable=False)
    relationship_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    first_seen_chapter = Column(Integer, nullable=True)
    last_seen_chapter = Column(Integer, nullable=True)
    confidence = Column(Float, default=1.0)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    project = relationship("StoryProjectDB", back_populates="graph_edges")
    source_node = relationship("GraphNodeDB", back_populates="source_edges",
                               foreign_keys=[source_node_id])
    target_node = relationship("GraphNodeDB", back_populates="target_edges",
                               foreign_keys=[target_node_id])

class GraphEventDB(Base):
    """圖譜變動事件日誌（append-only，C 方案升級基礎）"""
    __tablename__ = 'graph_events'
    __table_args__ = (
        Index('ix_graph_events_project_chapter', 'project_id', 'chapter_num'),
        Index('ix_graph_events_type', 'event_type'),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    chapter_num = Column(Integer, nullable=True)
    event_type = Column(String(50), nullable=False)  # ADD/UPDATE/MERGE/DELETE
    entity_type = Column(String(20), nullable=False)  # node/edge
    entity_id = Column(String(50), nullable=False)
    delta_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("StoryProjectDB", back_populates="graph_events")

# ================= Obsidian Vault 同步表 =================

class VaultFileDB(Base):
    """Vault 文件追蹤：記錄每個 Obsidian markdown 文件的同步狀態"""
    __tablename__ = 'vault_files'
    __table_args__ = (
        Index('ix_vault_files_project_path', 'project_id', 'relative_path', unique=True),
        Index('ix_vault_files_project_status', 'project_id', 'sync_status'),
    )

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    relative_path = Column(String(500), nullable=False)   # 相對於 vault 根目錄
    file_category = Column(String(50))                     # character / setting / chapter / outline / other
    content_hash = Column(String(64))                      # SHA-256 hex digest
    sync_status = Column(String(20), default="pending")    # pending / synced / error
    sync_error = Column(Text, nullable=True)
    node_id = Column(String(50), nullable=True)            # 關聯的 GraphNodeDB.id（結構化文件）
    chapter_num = Column(Integer, nullable=True)           # 關聯的章節號（章節文件）
    file_modified = Column(DateTime, nullable=True)        # 文件系統 mtime
    research_status = Column(String, nullable=True)       # None(非研究)/raw/incubating/validated/committed/absorbed
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    project = relationship("StoryProjectDB", back_populates="vault_files")


# ================= 因果圖引擎表 =================

class CausalNodeDB(Base):
    """因果節點：故事中的因果事件節點"""
    __tablename__ = 'causal_nodes'
    __table_args__ = (
        Index('ix_causal_nodes_session', 'session_id'),
        Index('ix_causal_nodes_storyline', 'session_id', 'storyline_id'),
        Index('ix_causal_nodes_source', 'session_id', 'source_type', 'source_id'),
    )

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=True)

    # 多態事件引用
    source_type = Column(String(30))   # ROUND / STORYLINE_ROUND / FREE
    source_id = Column(String(50))     # 對應的 round ID 或自由 ID

    # 因果內容
    event_summary = Column(Text)
    chapter_ref = Column(String(100))  # "第3章-紅岸基地"
    round_num = Column(Integer)

    # 因果重要性
    causal_weight = Column(Float, default=1.0)    # 0.0-10.0
    is_root_cause = Column(Boolean, default=False)

    # 元數據
    characters_involved = Column(JSON)  # ["葉文潔", "楊衛寧"]

    created_at = Column(DateTime, default=utc_now)


class CausalEdgeDB(Base):
    """因果邊：有向帶權因果關係"""
    __tablename__ = 'causal_edges'
    __table_args__ = (
        Index('ix_causal_edges_session', 'session_id'),
        Index('ix_causal_edges_source', 'source_node_id'),
        Index('ix_causal_edges_target', 'target_node_id'),
        Index('ix_causal_edges_type', 'causal_type'),
    )

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    source_node_id = Column(String(50), ForeignKey('causal_nodes.id'), nullable=False)
    target_node_id = Column(String(50), ForeignKey('causal_nodes.id'), nullable=False)

    # 因果類型
    causal_type = Column(String(30))   # DIRECT / INDIRECT / CONDITIONAL / CATALYST / INHIBITING

    # 因果強度
    strength = Column(Float, default=0.7)     # 0.0-1.0
    confidence = Column(Float, default=0.8)   # 0.0-1.0 LLM 信心

    # 描述
    description = Column(Text)         # "葉文潔按下發射鍵導致三體世界收到信號"
    mechanism = Column(Text)           # 因果機制

    # 跨線標記
    crosses_storyline = Column(Boolean, default=False)

    # v2: 邊撤銷機制
    is_revoked = Column(Boolean, default=False)          # 被後續事件撤銷
    revoked_by_id = Column(String(50), ForeignKey('causal_edges.id'), nullable=True)  # 撤銷者邊 ID

    created_at = Column(DateTime, default=utc_now)


class CausalConflictDB(Base):
    """因果衝突記錄 — v2 衝突檢測"""
    __tablename__ = 'causal_conflicts'
    __table_args__ = (
        Index('ix_causal_conflicts_session', 'session_id'),
        Index('ix_causal_conflicts_status', 'session_id', 'status'),
    )

    id = Column(String(50), primary_key=True)
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)

    # 衝突類型
    conflict_type = Column(String(30), nullable=False)  # LOOP / CONTRADICTION

    # 涉及的節點和邊
    involved_node_ids = Column(JSON, default=list)       # ["cn_xxx", "cn_yyy"]
    involved_edge_ids = Column(JSON, default=list)       # ["ce_xxx", "ce_yyy"]

    # 衝突描述
    description = Column(Text)                           # 人類可讀描述
    detected_at_round = Column(Integer)                  # 檢測到衝突的輪次

    # LLM 判斷結果
    llm_verdict = Column(Text, nullable=True)            # LLM 對衝突的判斷
    is_real_conflict = Column(Boolean, default=None)     # None=未判斷, True=真衝突, False=誤報
    resolution = Column(Text, nullable=True)             # 解決方案描述

    # 狀態
    status = Column(String(20), default="DETECTED")      # DETECTED / JUDGED / RESOLVED / FALSE_POSITIVE
    resolved_edge_id = Column(String(50), ForeignKey('causal_edges.id'), nullable=True)  # 被撤銷的邊

    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


# ================= 研究圖譜表 (ResearchGraph) =================

class ResearchNodeDB(Base):
    """研究圖譜節點 — 靈感、參考、假設、概念等未定型研究素材"""
    __tablename__ = 'research_nodes'
    __table_args__ = (
        Index('ix_research_nodes_project_id', 'project_id'),
    )

    id = Column(String(50), primary_key=True)          # rn_<uuid12>
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    source_file = Column(String(50), ForeignKey('vault_files.id'), nullable=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=True)
    node_type = Column(String(30), nullable=False)   # inspiration / reference / hypothesis / concept
    status = Column(String(20), default='raw')  # raw → incubating → validated → committed → absorbed
    attributes = Column(Text, nullable=True)         # JSON string
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    project = relationship("StoryProjectDB", back_populates="research_nodes")

class ResearchEdgeDB(Base):
    """研究圖譜邊 — 研究素材之間的語義關聯"""
    __tablename__ = 'research_edges'
    __table_args__ = (
        Index('ix_research_edges_project_id', 'project_id'),
        # UniqueConstraint 由 _sa 決定不重複
    )

    id = Column(String(50), primary_key=True)          # re_<uuid12>
    project_id = Column(String(50), ForeignKey('story_projects.id'), nullable=False)
    source_id = Column(String(50), ForeignKey('research_nodes.id'), nullable=False)
    target_id = Column(String(50), ForeignKey('research_nodes.id'), nullable=False)
    relation_type = Column(String(30), nullable=False)  # supports / contradicts / inspires / derives_from / related_to
    strength = Column(Float, nullable=True)                # 0-1, NULL 表示不確定
    evidence = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("StoryProjectDB", back_populates="research_edges")


# ================= 意識投影表 (Consciousness Prism) =================

class ConsciousnessProjectionDB(Base):
    """棱鏡 session 狀態 — 意識投影 Agent 持久化"""
    __tablename__ = 'consciousness_projection'
    __table_args__ = (
        Index('ix_cp_session_id', 'session_id'),
    )

    id = Column(String(50), primary_key=True)                # cp_<hex>
    session_id = Column(String(50), ForeignKey('simulation_sessions.id'), nullable=False)
    storyline_id = Column(String(50), ForeignKey('storylines.id'), nullable=True)

    # 意識源狀態
    consciousness_name = Column(String(100), default="")
    lucidity = Column(Float, default=0.0)                     # 0.0 → 1.0
    current_layer = Column(Integer, default=0)                # 0-3
    spectrum = Column(Text, default="{}")                     # JSON: {折射軸: 探索深度}
    accumulated_fragments = Column(Text, default="[]")        # JSON: [{refraction_axis, depth, memory}]

    # 當前投影狀態（可為空 = 在海灘，無化身）
    active_projection_name = Column(String(100), nullable=True)
    active_refraction_axis = Column(String(30), nullable=True)
    host_profile = Column(Text, nullable=True)                # JSON
    memory_leak = Column(Float, default=0.0)
    host_identity_intact = Column(Boolean, default=True)

    # 元數據
    rounds_per_projection = Column(Integer, default=3)
    projection_round_index = Column(Integer, default=0)
    total_projections_completed = Column(Integer, default=0)

    # 配置
    host_profiles = Column(Text, nullable=True)               # JSON: 可用宿主列表
    story_premise = Column(Text, default="")
    narrative_style = Column(Text, nullable=True)             # JSON

    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


# ================= WoshiStyle V5: Motif + 情緒軌跡 =================

class MotifDB(Base):
    """跨章節 Motif 記憶"""
    __tablename__ = 'motifs'

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), nullable=False, index=True)
    chapter_index = Column(Integer, nullable=False, default=0)
    motif_type = Column(String(30), nullable=False)     # image / theme / phrase / rhythm
    content = Column(Text, nullable=False)
    emotional_tag = Column(String(50), nullable=True)
    strength = Column(Float, default=0.5)
    status = Column(String(20), default="active")       # active / dissolved
    source_motif_id = Column(String(50), nullable=True) # 變奏來源
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


class EmotionNodeDB(Base):
    """情緒軌跡節點"""
    __tablename__ = 'emotion_nodes'

    id = Column(String(50), primary_key=True)
    project_id = Column(String(50), nullable=False, index=True)
    chapter_index = Column(Integer, nullable=False)
    emotion = Column(String(30), nullable=False)         # neutral / curiosity / dislocation / suspension / recognition / afterglow
    intensity = Column(Float, nullable=False, default=0.5)  # 0.0 ~ 1.0
    fugue_stage = Column(String(30), nullable=True)      # motif_A / variation_A1 / contrast_B / distortion / return_A / dissolve
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


# ================= 初始化 =================

# Import models so they register with Base before create_all
from .llm_call_log import LLMCallLogDB  # noqa: E402, F401

# Enable WAL mode for concurrent read/write safety
@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()

Base.metadata.create_all(bind=engine)
