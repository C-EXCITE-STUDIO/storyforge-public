"""VariationEngine — Motif 變奏邏輯

根據目標情緒推薦變奏方向。
V5 只做手動標注，此模組提供變奏方向建議。
"""

from typing import Optional, Dict

# 情緒 → 變奏方向映射
_VARIATION_MAP: Dict[str, Dict[str, str]] = {
    "image": {
        "curiosity": "將靜態意象轉為動態（如：月光 → 月光在水面碎裂）",
        "dislocation": "引入矛盾或不可能的組合（如：月光 → 月光燃燒著水面）",
        "suspension": "延長意象的懸浮感（如：月光 → 月光停在空中不落）",
        "recognition": "回歸原始意象的清晰版本",
        "afterglow": "讓意象漸漸消散（如：月光 → 月光的餘暉）",
    },
    "theme": {
        "curiosity": "反轉主題的某個面向",
        "dislocation": "讓主題與對立主題碰撞",
        "suspension": "懸置主題的結論",
        "recognition": "主題的真相浮現",
        "afterglow": "主題的餘韻",
    },
    "phrase": {
        "curiosity": "替換關鍵詞為近義但更生動的詞",
        "dislocation": "打破語序或語法習慣",
        "suspension": "延長句子、增加省略號",
        "recognition": "回歸最清晰直接的表達",
        "afterglow": "簡化為碎片或回音",
    },
    "rhythm": {
        "curiosity": "加速節奏，縮短句長",
        "dislocation": "打破節奏規律",
        "suspension": "拉長停頓，增加留白",
        "recognition": "恢復穩定節奏",
        "afterglow": "節奏漸漸放緩至靜止",
    },
}


def suggest_variation(
    motif_type: str,
    target_emotion: str,
) -> Optional[str]:
    """根據 motif 類型和目標情緒，推薦變奏方向

    Args:
        motif_type: image / theme / phrase / rhythm
        target_emotion: 目標情緒

    Returns:
        變奏方向描述，如果找不到則返回 None
    """
    type_map = _VARIATION_MAP.get(motif_type, {})
    return type_map.get(target_emotion)
