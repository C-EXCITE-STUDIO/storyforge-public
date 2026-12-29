from typing import Dict, Optional

# 語言適配器註冊表
_ADAPTERS: Dict[str, dict] = {}


def register_adapter(adapter: dict):
    """註冊一個語言適配器"""
    lang = adapter.get("lang", "")
    if lang:
        _ADAPTERS[lang] = adapter


def get_adapter(lang: str = "zh-TW") -> dict:
    """獲取語言適配器，不存在則返回默認 zh-TW"""
    if lang in _ADAPTERS:
        return _ADAPTERS[lang]
    # 默認用 zh-TW
    from .zh_tw import ZH_TW_ADAPTER
    return ZH_TW_ADAPTER


def list_adapters() -> Dict[str, str]:
    """列出所有已註冊的語言適配器"""
    return {lang: adapter.get("name", lang) for lang, adapter in _ADAPTERS.items()}


def switch_lang(lang: str) -> dict:
    """切換語言，返回新的適配器。用於運行時切換繁簡體。"""
    adapter = get_adapter(lang)
    if not adapter:
        raise ValueError(f"未註冊的語言適配器: {lang}，可用: {list(list_adapters().keys())}")
    return adapter


# 自動註冊內建適配器
from .zh_tw import ZH_TW_ADAPTER
from .zh_cn import ZH_CN_ADAPTER
from .ja import JA_ADAPTER
from .en import EN_ADAPTER

register_adapter(ZH_TW_ADAPTER)
register_adapter(ZH_CN_ADAPTER)
register_adapter(JA_ADAPTER)
register_adapter(EN_ADAPTER)
