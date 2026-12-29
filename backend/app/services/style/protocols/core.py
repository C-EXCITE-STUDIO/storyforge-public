"""風格核心定義協議（V4/V5）

風格的「種子」。定義風格是什麼，不涉及怎麼用。
所有字段都有默認值，確保空實例不會報錯。
"""

from typing import Dict, List, Optional


class StyleDefinition:
    """風格定義的結構化容器（WoshiStyle V4/V5）

    Attributes:
        name: 風格名稱
        version: 版本號
        core_principle: 核心原則（如 perception_precedes_narration）
        generation_pipeline: 生成管道步驟
        paragraph_structure: 段落結構
        sentence_system: 句式系統（長短比例、斷裂間隔）
        imagery_engine: 意象引擎（域、跨域、禁純抽象）
        sensory_engine: 感官引擎（通道、位移模式）
        subject_system: 主語系統（非人主語比例）
        temporal_engine: 時間引擎（非線性效果）
        ending_engine: 結尾引擎（禁收束、結尾類型）
        fugue_structure: 賦格結構（V5）
        emotional_trajectory: 情緒軌跡（V5）
        prose_samples: 範例文本列表
        rhythm: 節奏規則
        connectors: 連接詞用法
        paragraph_arc: 段落弧線描述
        forbidden_patterns: 禁用模式
    """

    def __init__(
        self,
        name: str = "default",
        version: str = "0.1",
        # V4 核心生成協議
        core_principle: str = "",
        generation_pipeline: Optional[List[str]] = None,
        paragraph_structure: Optional[dict] = None,
        sentence_system: Optional[dict] = None,
        imagery_engine: Optional[dict] = None,
        sensory_engine: Optional[dict] = None,
        subject_system: Optional[dict] = None,
        temporal_engine: Optional[dict] = None,
        ending_engine: Optional[dict] = None,
        # V5 結構
        fugue_structure: Optional[List[str]] = None,
        emotional_trajectory: Optional[List[str]] = None,
        # 舊版兼容
        prose_samples: Optional[List[dict]] = None,
        rhythm: Optional[dict] = None,
        imagery: Optional[dict] = None,
        connectors: Optional[dict] = None,
        paragraph_arc: str = "",
        forbidden_patterns: Optional[List[str]] = None,
    ):
        self.name = name
        self.version = version
        # V4 核心
        self.core_principle = core_principle
        self.generation_pipeline = generation_pipeline or []
        self.paragraph_structure = paragraph_structure or {}
        self.sentence_system = sentence_system or {}
        self.imagery_engine = imagery_engine or {}
        self.sensory_engine = sensory_engine or {}
        self.subject_system = subject_system or {}
        self.temporal_engine = temporal_engine or {}
        self.ending_engine = ending_engine or {}
        # V5
        self.fugue_structure = fugue_structure or []
        self.emotional_trajectory = emotional_trajectory or []
        # 舊版兼容
        self.prose_samples = prose_samples or []
        self.rhythm = rhythm or {}
        self.imagery = imagery or {}
        self.connectors = connectors or {}
        self.paragraph_arc = paragraph_arc
        self.forbidden_patterns = forbidden_patterns or []

    def is_empty(self) -> bool:
        """是否為空定義（沒有實際內容）"""
        return (
            not self.prose_samples
            and not self.rhythm
            and not self.imagery
            and not self.imagery_engine
            and not self.generation_pipeline
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "core_principle": self.core_principle,
            "generation_pipeline": self.generation_pipeline,
            "paragraph_structure": self.paragraph_structure,
            "sentence_system": self.sentence_system,
            "imagery_engine": self.imagery_engine,
            "sensory_engine": self.sensory_engine,
            "subject_system": self.subject_system,
            "temporal_engine": self.temporal_engine,
            "ending_engine": self.ending_engine,
            "fugue_structure": self.fugue_structure,
            "emotional_trajectory": self.emotional_trajectory,
            "prose_samples": self.prose_samples,
            "rhythm": self.rhythm,
            "imagery": self.imagery,
            "connectors": self.connectors,
            "paragraph_arc": self.paragraph_arc,
            "forbidden_patterns": self.forbidden_patterns,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "StyleDefinition":
        allowed = cls.__init__.__code__.co_varnames
        return cls(**{k: v for k, v in data.items() if k in allowed})


# ============================================================
# 預構建的 V4 默認定義（我式文體出廠設定）
# ============================================================

WOSHI_V4_DEFAULT = StyleDefinition(
    name="WoshiStyle_v4",
    version="4.0",
    core_principle="perception_precedes_narration",
    generation_pipeline=[
        "field_activation",
        "sensory_binding",
        "temporal_distortion",
        "subject_displacement",
        "soft_resolution",
    ],
    paragraph_structure={
        "sentences_per_paragraph": "3-6",
        "flow": ["entry", "suspension", "distortion", "pause", "echo"],
    },
    sentence_system={
        "length_mix": {"short": "30-45%", "medium": "35-50%", "long": "10-25%"},
        "mandatory_break_interval": "every 1-2 sentences",
        "break_methods": ["dash", "soft_comma", "standalone_fragment"],
    },
    imagery_engine={
        "required_domains": ["light", "air", "boundary", "time"],
        "min_domains": 2,
        "cross_domain_required": True,
        "forbid_abstract_only": True,
    },
    sensory_engine={
        "primary_channel": "visual",
        "secondary_channels": ["touch", "sound", "spatial"],
        "mandatory_shift": True,
        "shift_patterns": [
            "visual_to_touch",
            "sound_to_air",
            "space_to_time",
        ],
    },
    subject_system={
        "non_human_subject_ratio": ">=50%",
        "human_role": "observer_or_trigger",
        "world_as_subject": True,
    },
    temporal_engine={
        "non_linear": True,
        "required_effects": ["delay", "freeze", "overlap"],
        "time_materialization": True,
    },
    ending_engine={
        "no_explicit_conclusion": True,
        "ending_types": ["identity_shift", "world_response", "temporal_fold"],
        "final_line_rule": "semantic_softening",
    },
    fugue_structure=[
        "motif_A",
        "variation_A1",
        "contrast_B",
        "distortion",
        "return_A",
        "dissolve",
    ],
    emotional_trajectory=[
        "neutral",
        "curiosity",
        "dislocation",
        "suspension",
        "recognition",
        "afterglow",
    ],
    forbidden_patterns=[
        "因为所以", "因此", "总而言之", "综上所述",
        "這就是", "所以", "總之", "他明白了",
        "她终于理解", "换句话说",
    ],
)
