"""語言適配層 — 簡體中文

V4 規範中 zh 語言的簡體中文版本。
與 zh_tw 對稱，但使用簡體字詞彙。
"""

ZH_CN_ADAPTER = {
    "lang": "zh-CN",
    "name": "简体中文",

    # 斷句標記（用於 checker 分析句長）
    "sentence_endings": ["。", "——", "！", "？"],
    "clause_endings": ["，", "、"],

    # 連接詞映射
    "connectors": {
        "juxtaposition": "像",
        "dash_fold": "——",
        "inner_freq": "（）",
    },

    # 感官域詞彙（用於意象覆蓋度檢查）
    "sensory_domains": {
        "温度触感": ["冷", "热", "温", "凉", "指尖", "掌心", "皮肤"],
        "水潮湿": ["水", "潮", "湿", "滴", "海", "雨"],
        "镜面倒影": ["镜", "映", "倒影", "反射", "水面"],
        "日常错位": ["鞋", "门", "纸条", "水龙头", "走廊"],
    },

    # 段落分隔
    "paragraph_break": "\n\n",

    # 風格描述用語（注入 prompt 時使用）
    "style_terms": {
        "通感": "感官通道跳跃（视觉→触觉、听觉→身体部位）",
        "偏移": "叙述不确定性的自然摇摆",
        "残像": "前一个感知的余韵在下一句残留",
    },

    # V4 語法偏好
    "syntax": {
        "prefer_parataxis": True,
        "avoid_heavy_connectors": True,
    },

    # V4 簽名模式
    "signature_patterns": [
        "空气先于动作",
        "光触碰身体",
        "时间被描述为物质",
    ],

    # V4 結尾語調
    "ending_tone": "留白 + 轻悬",
}
