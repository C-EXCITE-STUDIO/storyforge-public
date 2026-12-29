"""語言適配層 — 日本語（V4）

V4 規範中 ja 語言的日本語版本。
核心特徵：ambiguity_and_presence（曖昧與在場）。
"""

JA_ADAPTER = {
    "lang": "ja",
    "name": "日本語",

    # V4 核心特徵
    "core_feature": "ambiguity_and_presence",

    # 斷句標記
    "sentence_endings": ["。", "——", "…", "！"],
    "clause_endings": ["、", "〜"],

    # 句末模糊表現（V4 規範定義）
    "sentence_endings_soft": [
        "気がした",
        "ようだった",
        "ままだった",
        "みたいに",
    ],

    # 連接詞映射
    "connectors": {
        "juxtaposition": "のように",
        "dash_fold": "——",
        "inner_freq": "（）",
    },

    # 感官域詞彙
    "sensory_domains": {
        "温度触感": ["冷たい", "温かい", "指先", "肌", "手のひら"],
        "水潮湿": ["水", "湿気", "滴", "海", "雨"],
        "鏡面倒影": ["鏡", "映り込み", "反射", "水面"],
        "日常錯位": ["靴", "扉", "紙切れ", "蛇口", "廊下"],
    },

    # 段落分隔
    "paragraph_break": "\n\n",

    # 風格描述用語
    "style_terms": {
        "気配": "感覚の前に空気が変わる",
        "ずれ": "叙述の不確定性が自然に揺れる",
        "残像": "前の知覚の余韻が次の文に残る",
    },

    # V4 語法偏好
    "syntax": {
        "subject_omission": True,
        "soft_ambiguity": True,
    },

    # V4 規則
    "rules": {
        "subject_omission": True,
        "soft_ambiguity": True,
    },

    # V4 簽名模式
    "signature_patterns": [
        "気配が先に現れる",
        "空気が触れる",
        "時間が滲む",
    ],

    # V4 結尾語調
    "ending_tone": "余韻",
}
