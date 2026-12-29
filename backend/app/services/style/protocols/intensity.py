"""風格強度控制器（V4 S1-S5）

根據場景上下文決定風格注入的強度等級。
不調 LLM，純規則。

強度等級（S1-S5）源自 V4 規範：
- S1: 輕度風格（少量意象、弱時間扭曲、接近正常敘事）
- S2: 基礎我式文體（感知優先、輕微錯位）
- S3: 標準強度（明顯場域感、時間輕度折疊）
- S4: 高強度（主語脫離、世界主導表達）
- S5: 極限狀態（幾乎無人物、時間完全非線性、語言接近意識流）
"""

from typing import Optional


# V4 S1-S5 強度等級定義
INTENSITY_LEVELS = {
    "S1": {
        "strength": 0.2,
        "label": "輕度風格",
        "hint": "少量意象。弱時間扭曲。接近正常敘事",
        "features": ["少量意象", "弱時間扭曲", "接近正常敘事"],
    },
    "S2": {
        "strength": 0.4,
        "label": "基礎我式文體",
        "hint": "感知優先。輕微錯位",
        "features": ["感知優先", "輕微錯位"],
    },
    "S3": {
        "strength": 0.6,
        "label": "標準強度",
        "hint": "明顯場域感。時間輕度折疊",
        "features": ["明顯場域感", "時間輕度折疊"],
    },
    "S4": {
        "strength": 0.8,
        "label": "高強度",
        "hint": "主語脫離。世界主導表達",
        "features": ["主語脫離", "世界主導表達"],
    },
    "S5": {
        "strength": 1.0,
        "label": "極限狀態",
        "hint": "幾乎無人物。時間完全非線性。語言接近意識流",
        "features": ["幾乎無人物", "時間完全非線性", "語言接近意識流"],
    },
}

# 棱鏡層級 → S級別 映射（向後兼容）
LAYER_TO_S_LEVEL = {
    0: "S1",
    1: "S2",
    2: "S4",
    3: "S3",
}

# 棱鏡層級預設強度（舊接口兼容）
LAYER_PROFILES = {
    0: INTENSITY_LEVELS["S1"],
    1: INTENSITY_LEVELS["S2"],
    2: INTENSITY_LEVELS["S4"],
    3: INTENSITY_LEVELS["S3"],
}

DEFAULT_PROFILE = INTENSITY_LEVELS["S2"]


class IntensityController:
    """風格強度控制器（V4 S1-S5）"""

    def resolve(self, context: dict) -> dict:
        """根據上下文解析風格強度

        支持兩種方式：
        1. 直接指定 s_level: "S1"-"S5"
        2. 通過 prism layer 自動映射

        Args:
            context: 包含 s_level, layer, tension 等鍵的字典

        Returns:
            {"strength": 0.0-1.0, "hint": "描述", "s_level": "S1"-"S5", "label": "中文標籤"}
        """
        # 優先使用明確指定的 S 級別
        s_level = context.get("s_level")

        if s_level and s_level in INTENSITY_LEVELS:
            profile = dict(INTENSITY_LEVELS[s_level])
        else:
            # 從棱鏡層級映射
            layer = context.get("layer")
            if layer is not None and layer in LAYER_TO_S_LEVEL:
                s_level = LAYER_TO_S_LEVEL[layer]
                profile = dict(INTENSITY_LEVELS[s_level])
            else:
                s_level = "S2"
                profile = dict(DEFAULT_PROFILE)

        profile["s_level"] = s_level

        # 張力微調：高張力場景提升一個 S 級別（但不超過 S5）
        tension = context.get("tension", 0.5)
        if tension > 0.8:
            s_num = int(s_level[1])
            if s_num < 5:
                bumped = f"S{s_num + 1}"
                profile.update(INTENSITY_LEVELS[bumped])
                profile["s_level"] = bumped

        return profile

    def get_level(self, s_level: str) -> dict:
        """直接獲取指定級別的配置"""
        return dict(INTENSITY_LEVELS.get(s_level, DEFAULT_PROFILE))

    def list_levels(self) -> dict:
        """列出所有可用級別"""
        return dict(INTENSITY_LEVELS)
