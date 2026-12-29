"""WoshiStyleEngine — 可插拔的風格引擎（V4/V5）

核心設計原則：
1. 不調 LLM（build_style_block 只拼 prompt，check 只用規則）
2. 可隨時摘除（刪除 style/ 目錄即可，NarrativeAgent 自動回退到原有邏輯）
3. 可擴展（新語言加 adapter，新規則加 checker 規則）
4. 支持簡繁切換（zh-CN / zh-TW）

使用方式：
    # 在 engine.py 中（可選注入）
    try:
        from ..style import WoshiStyleEngine
        style_engine = WoshiStyleEngine()
    except ImportError:
        style_engine = None

    narrative_agent = NarrativeAgent(style_engine=style_engine)
"""

import os
import logging
from typing import Optional, TYPE_CHECKING

from jinja2 import Template

from .protocols.core import StyleDefinition, WOSHI_V4_DEFAULT
from .protocols.intensity import IntensityController
from .adapters import get_adapter, switch_lang, list_adapters
from .checker import StyleChecker, StyleReport

if TYPE_CHECKING:
    from ...utils.llm_client import LLMClient

logger = logging.getLogger(__name__)


class WoshiStyleEngine:
    """風格引擎主類（V4/V5）

    職責：
    - build_style_block(context) → 構建注入到 prompt 的風格段
    - check(text) → 純規則自檢
    - polish(text, context) → 自檢 + 可選 LLM 修正（未來）
    - set_lang(lang) → 切換語言（zh-CN / zh-TW）

    不調 LLM 的方法：build_style_block, check
    可能調 LLM 的方法：polish（僅在 check 不通過時）
    """

    def __init__(
        self,
        style_def: Optional[StyleDefinition] = None,
        lang: str = "zh-TW",
        llm_client: Optional["LLMClient"] = None,
    ):
        # 使用 V4 默認定義（如果沒有提供）
        self.style_def = style_def or WOSHI_V4_DEFAULT
        self._lang = lang
        self.adapter = get_adapter(lang)
        self.intensity = IntensityController()
        self.checker = StyleChecker(self.style_def, self.adapter)

        # V5: 可選 LLM 客戶端（用於 polish 修正）
        self._llm_client = llm_client

        # 加載 prompt 模板
        self._style_block_tpl = self._load_template("style_block.txt")
        self._selfcheck_tpl = self._load_template("selfcheck.txt")

    @property
    def lang(self) -> str:
        """當前語言"""
        return self._lang

    def set_lang(self, lang: str):
        """切換語言（zh-CN / zh-TW）

        切換後自動更新 adapter 和 checker 的語言相關配置。
        """
        if lang == self._lang:
            return
        self._lang = lang
        self.adapter = switch_lang(lang)
        # checker 不依賴 adapter 做語言切換（關鍵詞是固定的中文），
        # 但重新構建以保持一致性
        self.checker = StyleChecker(self.style_def, self.adapter)

    def build_style_block(self, context: dict) -> str:
        """根據場景上下文構建風格段文本

        Args:
            context: {
                "narrative_style": dict,  # 原始 narrative_style 配置
                "layer": int,           # 棱鏡層級（可選）
                "s_level": str,         # V4 S級別（可選，覆蓋 layer）
                "tension": float,       # 張力（可選）
                "mood": str,            # 情緒（可選）
            }

        Returns:
            注入到 prompt 中的風格段字符串
        """
        narrative_style = context.get("narrative_style", {})

        # 如果風格定義為空，回退到原有邏輯
        if self.style_def.is_empty():
            return self._build_fallback_block(narrative_style)

        # 解析強度
        intensity_profile = self.intensity.resolve(context)
        strength = intensity_profile["strength"]
        strength_hint = intensity_profile["hint"]
        s_level = intensity_profile.get("s_level", "S2")
        label = intensity_profile.get("label", "基礎我式文體")

        # 選擇範例
        selected_sample = self._pick_sample(context)

        # 構建風格段
        pov = narrative_style.get("pov", "第三人稱全知視角")
        prose = narrative_style.get("prose", "")
        pacing = narrative_style.get("pacing", "心理與意境並重")

        # V4 核心原則
        core_principle = self.style_def.core_principle
        pipeline_desc = " → ".join(self.style_def.generation_pipeline) if self.style_def.generation_pipeline else ""

        # V4 段落結構
        para_flow = ""
        if self.style_def.paragraph_structure:
            flow = self.style_def.paragraph_structure.get("flow", [])
            if flow:
                para_flow = " → ".join(flow)

        # V4 句式系統
        sentence_hint = ""
        if self.style_def.sentence_system:
            mix = self.style_def.sentence_system.get("length_mix", {})
            if mix:
                sentence_hint = f"短句{mix.get('short', '30-45%')} / 中句{mix.get('medium', '35-50%')} / 長句{mix.get('long', '10-25%')}"

        # 簽名模式（從 adapter 獲取）
        signature = self.adapter.get("signature_patterns", [])

        # 結尾語調
        ending_tone = self.adapter.get("ending_tone", "留白 + 輕懸")

        # 使用模板
        if self._style_block_tpl:
            return self._style_block_tpl.format(
                pov=pov,
                prose=prose,
                pacing=pacing,
                s_level=s_level,
                label=label,
                strength_hint=strength_hint if strength >= 0.6 else "",
                core_principle=core_principle,
                pipeline_desc=pipeline_desc,
                para_flow=para_flow,
                sentence_hint=sentence_hint,
                signature_display="；".join(signature) if signature else "",
                ending_tone=ending_tone,
                selected_sample=selected_sample or "",
                rhythm_hint=self._build_rhythm_hint(strength),
                imagery_hint=self._build_imagery_hint(strength),
                tone_keywords=self.style_def.imagery.get("tone_keywords", []),
                forbidden_display=", ".join(self.style_def.forbidden_patterns[:5]) if self.style_def.forbidden_patterns else "",
                motif_hint=self._build_motif_hint(context),
            )

        # 模板加載失敗時的簡單 fallback
        return self._build_v4_fallback(pov, prose, pacing, s_level, label, core_principle)

    def check(self, text: str) -> StyleReport:
        """純規則自檢，不調 LLM

        Returns:
            StyleReport(score, issues, passes)
        """
        return self.checker.check(text)

    async def polish(self, text: str, context: dict = None) -> str:
        """自檢 + 可選 LLM 修正（V5）

        雙重開關控制：
        1. 環境變數 WOSHI_ENABLE_LLM_POLISH 必須為 "true"
        2. StyleDefinition 可額外禁用（預設允許）

        修正流程（最多 2 輪）：
        check → LLM 修正 → re-check → 如果仍不通過，再修一次 → 返回最終文本
        """
        report = self.check(text)
        if report.passes:
            return text

        # 檢查雙重開關
        if not self._is_llm_polish_enabled():
            return text

        # 需要有 LLM 客戶端
        if not self._llm_client:
            logger.warning("polish(): LLM client 未注入，跳過修正")
            return text

        # 最多修正 2 輪
        current_text = text
        for attempt in range(2):
            try:
                prompt = self._build_selfcheck_prompt(current_text, report)
                corrected = await self._llm_client.chat(
                    messages=[
                        {"role": "system", "content": "你是一位文學風格審校者。只返回修正後的完整文本。"},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.3,
                    max_tokens=4096,
                )
                if not corrected or not corrected.strip():
                    logger.warning("polish(): LLM 返回空文本，保留原文")
                    return current_text

                current_text = corrected.strip()
                report = self.check(current_text)
                if report.passes:
                    return current_text

            except Exception as e:
                logger.error("polish(): LLM 修正失敗 — %s", e)
                return current_text

        # 2 輪後仍不通過，返回最後版本
        return current_text

    def _is_llm_polish_enabled(self) -> bool:
        """檢查 LLM polish 是否啟用（雙重開關）"""
        env_enabled = os.environ.get("WOSHI_ENABLE_LLM_POLISH", "false").lower() == "true"
        if not env_enabled:
            return False
        # StyleDefinition 層級開關（預設允許）
        style_enabled = getattr(self.style_def, 'enable_llm_polish', True)
        return style_enabled

    def _build_selfcheck_prompt(self, text: str, report: StyleReport) -> str:
        """用 Jinja2 渲染 selfcheck.txt 模板"""
        if self._selfcheck_tpl:
            tpl = Template(self._selfcheck_tpl)
            # 構建風格規則摘要
            rules = []
            if self.style_def.forbidden_patterns:
                rules.append(f"禁用詞：{', '.join(self.style_def.forbidden_patterns[:10])}")
            if self.style_def.core_principle:
                rules.append(f"核心原則：{self.style_def.core_principle}")
            if self.style_def.imagery_engine:
                domains = self.style_def.imagery_engine.get("required_domains", [])
                if domains:
                    rules.append(f"意象域：{', '.join(domains)}")

            return tpl.render(
                style_rules_summary="\n".join(rules),
                issues=[{"rule": i.rule, "description": i.description, "location": i.location} for i in report.issues],
                original_text=text,
            )
        # 模板不存在時的 fallback
        issue_lines = "\n".join(f"- [{i.rule}] {i.description}" for i in report.issues)
        return f"修正以下風格問題：\n{issue_lines}\n\n原始文本：\n{text}"

    # === 語言切換 ===

    def available_languages(self) -> dict:
        """列出可用語言"""
        return list_adapters()

    # === 內部方法 ===

    def _load_template(self, filename: str) -> Optional[str]:
        """加載 prompt 模板"""
        tpl_dir = os.path.join(os.path.dirname(__file__), "prompts")
        tpl_path = os.path.join(tpl_dir, filename)
        if os.path.exists(tpl_path):
            with open(tpl_path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    def _pick_sample(self, context: dict) -> Optional[str]:
        """根據上下文選擇最合適的範例"""
        samples = self.style_def.prose_samples
        if not samples:
            return None

        mood = context.get("mood", "")

        # 嘗試匹配 mood
        for sample in samples:
            sample_mood = sample.get("mood", "")
            if mood and sample_mood and mood in sample_mood:
                return sample.get("text", "")

        # 沒匹配到，返回第一個
        return samples[0].get("text", "") if samples else None

    def _build_motif_hint(self, context: dict) -> str:
        """從 context 中提取 motif 並構建提示文本"""
        motifs_text = context.get("motifs", "")
        if not motifs_text:
            return ""
        return f"- 跨章記憶 Motif（請延續、變奏或消解）：\n{motifs_text}\n"

    def _build_rhythm_hint(self, strength: float) -> str:
        """根據強度構建節奏指引"""
        if not self.style_def.rhythm:
            return ""
        hints = []
        if strength >= 0.7:
            hints.append("高密度短句爆破，頻繁感知斷裂")
        elif strength >= 0.4:
            hints.append("中等密度，短句在感知斷裂處出現")
        else:
            hints.append("低密度，偶爾通感，讀者不一定察覺")
        return "；".join(hints)

    def _build_imagery_hint(self, strength: float) -> str:
        """根據強度構建意象指引"""
        if not self.style_def.imagery:
            # 嘗試從 imagery_engine 取
            if self.style_def.imagery_engine:
                domains = self.style_def.imagery_engine.get("required_domains", [])
                if domains:
                    return f"意象域：{', '.join(domains)}"
            return ""
        domains = self.style_def.imagery.get("domains", [])
        if not domains:
            return ""
        return f"意象域：{', '.join(domains[:4])}"

    def _build_v4_fallback(self, pov, prose, pacing, s_level, label, core_principle) -> str:
        """V4 模板加載失敗時的 fallback"""
        parts = [f"## 寫作風格要求 (CRITICAL) — {label} ({s_level})"]
        parts.append(f"- 核心原則：{core_principle}（感知先於敘事，意境重於情節）")
        parts.append(f"- 文風：我式文體（木之的文學風格，POV 可為第一/第二/第三人稱）")
        parts.append(f"- 參考視角：{pov}（可根據場景自由切換）")
        if prose:
            parts.append(f"- Prose：{prose}")
        parts.append(f"- 節奏(Pacing)：{pacing}")
        if self.style_def.generation_pipeline:
            parts.append(f"- 生成管道：{' → '.join(self.style_def.generation_pipeline)}")
        signature = self.adapter.get("signature_patterns", [])
        if signature:
            parts.append(f"- 簽名模式：{'；'.join(signature)}")
        parts.append(f"- 結尾語調：{self.adapter.get('ending_tone', '留白 + 輕懸')}")
        parts.append("請務必嚴格執行上述寫作風格！")
        return "\n".join(parts)

    def _build_fallback_block(self, narrative_style: dict) -> str:
        """回退到原有的 inline style_block 邏輯"""
        parts = ["## 寫作風格要求 (CRITICAL)"]
        if narrative_style.get("pov"):
            parts.append(f"- 視角(POV)：{narrative_style['pov']}")
        if narrative_style.get("prose"):
            parts.append(f"- 文風(Prose)：{narrative_style['prose']}")
        if narrative_style.get("pacing"):
            parts.append(f"- 節奏(Pacing)：{narrative_style['pacing']}")
        if narrative_style.get("era_vocabulary"):
            parts.append(f"- 時代用語：{narrative_style['era_vocabulary']}（禁止使用現代網絡用語）")
        if narrative_style.get("format_type", "narrative") != "narrative":
            parts.append(f"- 文體格式：{narrative_style['format_type']}（必須嚴格遵循此文體）")
        if narrative_style.get("prose_sample"):
            parts.append(f"- 文風範例（請模仿此風格）：\n{narrative_style['prose_sample']}")
        if narrative_style.get("forbidden_anachronisms"):
            parts.append(f"- ⚠️ 禁止使用：{', '.join(narrative_style['forbidden_anachronisms'])}")
        if narrative_style.get("tone_keywords"):
            parts.append(f"- 基調關鍵詞：{', '.join(narrative_style['tone_keywords'])}")
        parts.append("請務必嚴格執行上述寫作風格！")
        return "\n".join(parts)
