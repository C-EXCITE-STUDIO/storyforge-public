"""語言適配層 — English（V4）

V4 規範中 en 語言的英文版本。
核心特徵：minimalist_perceptual_prose（極簡感知散文）。
"""

EN_ADAPTER = {
    "lang": "en",
    "name": "English",

    # V4 核心特徵
    "style": "minimalist_perceptual_prose",

    # 斷句標記
    "sentence_endings": [".", "—", "...", "!"],
    "clause_endings": [",", ";", ":"],

    # 句式風格（V4 規範定義）
    "sentence_style": {
        "short_sentences": True,
        "fragment_allowed": True,
    },

    # 連接詞映射
    "connectors": {
        "juxtaposition": "like",
        "dash_fold": "—",
        "inner_freq": "()",
    },

    # 感官域詞彙
    "sensory_domains": {
        "temperature_touch": ["cold", "warm", "fingertips", "skin", "palm"],
        "water_moisture": ["water", "damp", "drop", "sea", "rain"],
        "mirror_reflection": ["mirror", "reflection", "glass", "water surface"],
        "everyday_displacement": ["shoes", "door", "note", "faucet", "hallway"],
    },

    # 段落分隔
    "paragraph_break": "\n\n",

    # 風格描述用語
    "style_terms": {
        "presence": "the air shifts before anything moves",
        "displacement": "narrative uncertainty sways naturally",
        "afterimage": "the last perception lingers into the next",
    },

    # V4 語法偏好
    "syntax": {
        "prefer_parataxis": True,
        "avoid_heavy_connectors": True,
    },

    # V4 禁止模式
    "forbidden": [
        "explicit explanation",
        "heavy logical connectors",
    ],

    # V4 簽名模式
    "signature_patterns": [
        "the air moved first",
        "light touches before action",
        "time behaves like substance",
    ],

    # V4 結尾語調
    "ending_tone": "open resonance",
}
