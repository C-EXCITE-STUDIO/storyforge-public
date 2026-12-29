"""WoshiStyleEngine — 可插拔的風格引擎（V4/V5）

核心設計原則：
1. 不調 LLM（build_style_block 只拼 prompt，check 只用規則）
2. 可隨時摘除（刪除 style/ 目錄即可，NarrativeAgent 自動回退到原有邏輯）
3. 可擴展（新語言加 adapter，新規則加 checker 規則）
4. 支持簡繁切換（zh-CN / zh-TW）

使用方式：
    try:
        from ..style import WoshiStyleEngine
        style_engine = WoshiStyleEngine(lang="zh-TW")  # 或 "zh-CN"
    except ImportError:
        style_engine = None

    narrative_agent = NarrativeAgent(style_engine=style_engine)
"""

from .engine import WoshiStyleEngine
from .protocols.core import StyleDefinition, WOSHI_V4_DEFAULT
from .protocols.intensity import IntensityController
from .checker import StyleChecker, StyleReport, StyleIssue
from .adapters import get_adapter, switch_lang, list_adapters

__all__ = [
    "WoshiStyleEngine",
    "StyleDefinition",
    "WOSHI_V4_DEFAULT",
    "IntensityController",
    "StyleChecker",
    "StyleReport",
    "StyleIssue",
    "get_adapter",
    "switch_lang",
    "list_adapters",
]
