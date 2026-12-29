import json
from typing import Dict, Any, List
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm

logger = get_logger('storyforge.agents.thematic')


class ThematicAnalyzer:
    """
    主題分析器 (Thematic Analyzer) (異步版)
    ————————————————————————————
    在每輪敘事生成後，評估該輪敘事對主題脊梁的覆蓋度，
    並返回結構化的主題報告。
    """
    def __init__(self):
        self.model_tier = "TIER_2_JSON"

    async def evaluate_thematic_coverage(self, narrative: str, thematic_spine: dict,
                                    storyline_title: str = "") -> dict:
        """
        評估單輪敘事對主題的覆蓋。
        返回格式: {"theme_name": coverage_score(0.0-1.0), ...}
        """
        primary = thematic_spine.get("primary_theme", "")
        subs = thematic_spine.get("sub_themes", [])
        all_themes = [primary] + subs if primary else subs

        if not all_themes:
            return {}

        themes_str = json.dumps(all_themes, ensure_ascii=False)

        system_prompt = f"""你是文學主題分析專家。請評估以下敘事片段對各個主題的覆蓋程度。

主題列表: {themes_str}

對每個主題，給出 0.0 到 1.0 的覆蓋分數：
- 0.0 = 完全未涉及
- 0.3 = 有隱約暗示
- 0.6 = 有明確體現
- 0.9 = 作為核心主旨深度展開
- 1.0 = 極其精彩的主題表達

輸出 JSON:
{{
    "coverage": {{"主題名": 0.6, ...}},
    "strongest_theme": "本輪最突出的主題",
    "weakest_theme": "最需要加強的主題",
    "suggestion": "對作者的一句話建議"
}}"""

        user_prompt = f"## 時間線: {storyline_title}\n\n## 敘事內容\n{narrative[:4000]}"

        result = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3
        )

        if not result:
            return {"coverage": {t: 0.0 for t in all_themes}, "strongest_theme": "", "weakest_theme": "", "suggestion": ""}

        return result

    def check_thematic_drift(self, coverage_history: List[dict], thematic_spine: dict) -> dict:
        """
        分析多輪的主題覆蓋歷史，檢測是否有主題長期被遺忘。
        返回需要「導演介入」強化的主題列表。
        (同步方法，不涉及 LLM)
        """
        primary = thematic_spine.get("primary_theme", "")
        subs = thematic_spine.get("sub_themes", [])
        all_themes = [primary] + subs if primary else subs

        if not all_themes or not coverage_history:
            return {"drifting_themes": [], "alert": False}

        # 計算每個主題的平均覆蓋度
        theme_avgs = {}
        for theme in all_themes:
            scores = [h.get("coverage", {}).get(theme, 0.0) for h in coverage_history]
            theme_avgs[theme] = sum(scores) / len(scores) if scores else 0.0

        # 找出低於 0.2 閾值的主題
        drifting = [t for t, avg in theme_avgs.items() if avg < 0.2]

        return {
            "drifting_themes": drifting,
            "theme_averages": theme_avgs,
            "alert": len(drifting) > 0,
            "message": f"⚠️ 以下主題正在被遺忘：{', '.join(drifting)}" if drifting else "✅ 主題覆蓋均衡"
        }
