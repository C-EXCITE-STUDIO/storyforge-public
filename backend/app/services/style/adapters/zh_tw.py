"""語言適配層 — 繁體中文（V4 增強版）

V4 規範中 zh 語言的繁體中文版本。
包含語法偏好、簽名模式、結尾語調等 V4 字段。
"""

ZH_TW_ADAPTER = {
    "lang": "zh-TW",
    "name": "繁體中文",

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
        "溫度觸感": ["冷", "熱", "溫", "涼", "指尖", "掌心", "皮膚"],
        "水潮濕": ["水", "潮", "濕", "滴", "海", "雨"],
        "鏡面倒影": ["鏡", "映", "倒影", "反射", "水面"],
        "日常錯位": ["鞋", "門", "紙條", "水龍頭", "走廊"],
    },

    # 段落分隔
    "paragraph_break": "\n\n",

    # 風格描述用語（注入 prompt 時使用）
    "style_terms": {
        "通感": "感官通道跳躍（視覺→觸覺、聽覺→身體部位）",
        "偏移": "敘述不確定性的自然搖擺",
        "殘像": "前一個感知的餘韻在下一句殘留",
    },

    # V4 語法偏好
    "syntax": {
        "prefer_parataxis": True,
        "avoid_heavy_connectors": True,
    },

    # V4 簽名模式
    "signature_patterns": [
        "空氣先於動作",
        "光觸碰身體",
        "時間被描述為物質",
    ],

    # V4 結尾語調
    "ending_tone": "留白 + 輕懸",
}
