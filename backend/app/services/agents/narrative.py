import json
import re
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm, async_stream_llm
from ..schemas.story_models import CharacterIntent
from ..prompts.round_narrative import ROUND_NARRATIVE_SYSTEM_PROMPT
from ...models.database import CharacterIntentDB
from ..context_manager import ContextBudgetManager

logger = get_logger('storyforge.agents')

class NarrativeAgent:
    """敘事 Agent：導演級執筆人 (異步版)"""
    def __init__(self, style_engine=None):
        self.creative_tier = "TIER_0_CREATIVE"
        self.reasoning_tier = "TIER_0_REASONING"
        self.context_manager = ContextBudgetManager(max_context_chars=300000)
        # 可插拔風格引擎（WoshiStyleEngine 或 None）
        self.style_engine = style_engine

    async def draft(self, author_intent: dict, base_context: str, resolution_result: str, intents: List[CharacterIntentDB], previous_draft: str = "", feedback: str = "") -> str:
        intents_context = "\n".join([f"[{i.character_name} 心理]: {i.inner_monologue}\n[{i.character_name} 行為]: {i.action_intent}" for i in intents])
        system_msg = f"你是頂尖小說家。\n主題：{author_intent.get('theme')}\n基調：{author_intent.get('tone')}\n必含：{author_intent.get('must_include')}\n心理基底：\n{intents_context}\n裁定結果：\n{resolution_result}"
        user_msg = f"場景：{base_context}\n原稿：{previous_draft}\n修改意見：{feedback}\n請輸出正文。"
        
        res = await async_call_llm(
            system_prompt=system_msg,
            user_prompt=user_msg,
            model_tier=self.creative_tier,
            expect_json=False,
            temperature=0.8
        )
        content = res.get("content", "")
        return re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()

    async def draft_stream(self, author_intent: dict, base_context: str, resolution_result: str, intents: List[CharacterIntentDB], previous_draft: str = "", feedback: str = ""):
        intents_context = "\n".join([f"[{i.character_name} 心理]: {i.inner_monologue}\n[{i.character_name} 行為]: {i.action_intent}" for i in intents])
        system_msg = f"你是頂尖小說家。\n主題：{author_intent.get('theme')}\n基調：{author_intent.get('tone')}\n必含：{author_intent.get('must_include')}\n心理基底：\n{intents_context}\n裁定結果：\n{resolution_result}"
        user_msg = f"場景：{base_context}\n原稿：{previous_draft}\n修改意見：{feedback}\n請輸出正文。"
        
        async for chunk in async_stream_llm(
            system_prompt=system_msg,
            user_prompt=user_msg,
            model_tier=self.creative_tier,
            temperature=0.8
        ):
            yield chunk

    async def critique(self, draft: str, intent: dict) -> tuple[str, int]:
        prompt = f"評閱以下初稿：\n意圖：{json.dumps(intent, ensure_ascii=False)}\n草稿：{draft}\n輸出JSON：{{ 'score': 8, 'critique': '修改意見' }}"
        data = await async_call_llm(
            system_prompt="你是主編。",
            user_prompt=prompt,
            model_tier=self.reasoning_tier,
            expect_json=True,
            temperature=0.3
        )
        if not data:
            data = {"score": 5, "critique": "解析失敗"}
        score = data.get("score", 0)
        try:
            score = int(float(score))
            score = max(0, min(10, score))
        except (ValueError, TypeError):
            score = 0
        return data.get("critique", ""), score

    async def draft_round(self, scene: dict, actions: List[dict], previous_context: str,
                    world_context: str, round_num: int,
                    triggered_foreshadowings: List[dict] = None) -> dict:
        """輪次敘事生成 (異步版)"""
        actions_desc = "\n".join([
            f"- {a.get('character_name', '?')}（{a.get('emotional_state', '?')}）：{a.get('description', '')}"
            for a in actions
        ])
        foreshadow_block = ""
        if triggered_foreshadowings:
            foreshadow_block = "\n\n【注意！以下伏筆必須作為核心轉折融入敘事】：\n" + \
                "\n".join([f"- {f.get('description', '')}（觸發條件已滿足）" for f in triggered_foreshadowings])

        consequence_block = ""
        pending = scene.get("pending_consequences", [])
        if pending:
            consequence_block = "\n\n【因果後果（必須在敘事中體現）】：\n" + \
                "\n".join([f"- {c}" for c in pending])

        correction_block = ""
        corrections = scene.get("law_corrections", [])
        if corrections:
            correction_block = "\n\n【法則修正（敘事不得違反）】：\n" + \
                "\n".join([f"- {c}" for c in corrections])

        # --- 風格段構建（支持可插拔風格引擎）---
        style_block = ""
        narrative_style = scene.get("narrative_style")
        if narrative_style:
            if self.style_engine:
                # 使用風格引擎構建（我式文體等）
                style_block = self.style_engine.build_style_block({
                    "narrative_style": narrative_style,
                    "layer": scene.get("prism_layer", 0),
                    "tension": scene.get("tension_level", 0.5),
                    "mood": scene.get("atmosphere", ""),
                })
            else:
                # 原有 inline 邏輯（無風格引擎時的回退）
                style_block = (
                    f"\n\n## 寫作風格要求 (CRITICAL)\n"
                    f"- 視角(POV)：{narrative_style.get('pov', '第三人稱全知視角')}\n"
                    f"- 文風(Prose)：{narrative_style.get('prose', '現代通俗文學')}\n"
                    f"- 節奏(Pacing)：{narrative_style.get('pacing', '情節與心理描寫並重')}\n"
                )
                if narrative_style.get('era_vocabulary'):
                    style_block += f"- 時代用語：{narrative_style['era_vocabulary']}（禁止使用現代網絡用語）\n"
                if narrative_style.get('format_type', 'narrative') != 'narrative':
                    style_block += f"- 文體格式：{narrative_style['format_type']}（必須嚴格遵循此文體）\n"
                if narrative_style.get('prose_sample'):
                    style_block += f"- 文風範例（請模仿此風格）：\n{narrative_style['prose_sample']}\n"
                if narrative_style.get('forbidden_anachronisms'):
                    style_block += f"- ⚠️ 禁止使用：{', '.join(narrative_style['forbidden_anachronisms'])}\n"
                if narrative_style.get('tone_keywords'):
                    style_block += f"- 基調關鍵詞：{', '.join(narrative_style['tone_keywords'])}\n"
                style_block += "請務必嚴格執行上述寫作風格！"

        # --- 結構回收指令（NESTED_SYMMETRIC 模式）---
        echo_block = ""
        echo_directive = scene.get("echo_directive", "")
        if echo_directive:
            echo_block = (
                f"\n\n## 結構回收指令 (CRITICAL — 此指令優先級高於一般風格指令)\n"
                f"{echo_directive}\n"
            )

        # --- 聚焦角色（導演干預）---
        focus_block = ""
        focus_character = scene.get("focus_character", "")
        if focus_character:
            focus_block = f"\n\n## 鏡頭聚焦\n本輪敘事應以「{focus_character}」為主要視角或重點描寫對象。"

        # --- 上下文預算分配 ---
        sections = {
            "previous_context": previous_context,
            "world_context": world_context,
            "foreshadow_block": foreshadow_block,
            "consequence_block": consequence_block,
            "correction_block": correction_block,
            "style_directives": style_block,
            "echo_directive": echo_block,
            "focus_block": focus_block
        }
        allocated = self.context_manager.allocate(sections)

        user_prompt = f"## 場景設定（第{round_num}輪）\n位置：{scene.get('location', '?')}\n" \
                      f"氛圍：{scene.get('atmosphere', '?')}\n張力：{scene.get('tension_level', 0.5)}\n\n" \
                      f"## 導演指示\n{scene.get('narrative_direction','')}\n" \
                      f"## 角色行動\n{actions_desc}\n\n" \
                      f"## 前情摘要\n{allocated.get('previous_context', '')}\n\n" \
                      f"## 世界觀\n{allocated.get('world_context', '')}" \
                      f"{allocated.get('foreshadow_block', '')}{allocated.get('consequence_block', '')}{allocated.get('correction_block', '')}" \
                      f"{allocated.get('style_directives', '')}{allocated.get('echo_directive', '')}{allocated.get('focus_block', '')}"
        
        return await async_call_llm(
            system_prompt=ROUND_NARRATIVE_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model_tier=self.creative_tier,
            expect_json=True,
            temperature=0.7
        )

    async def redraft_with_corrections(self, original_result: dict, violations: list,
                                        scene: dict, actions: list, previous_context: str,
                                        world_context: str, round_num: int) -> dict:
        """
        法則強制回路：接收違規信息，在保留故事連貫性的前提下修正敘事。

        Args:
            original_result: 原始 draft_round() 的返回值（含 narrative, key_developments 等）
            violations: 世界法則違規描述列表（每個元素是 violation dict）
            scene, actions, previous_context, world_context, round_num: 原始場景參數

        Returns:
            修正後的 round_result dict（格式與 draft_round 相同）
        """
        violation_block = "\n".join([
            f"- ❌ [{v.get('law_name', '未知法則')}] {v.get('description', str(v))}\n"
            f"  修正要求：{v.get('correction', '刪除違規內容')}\n"
            f"  法則懲罰：{v.get('punishment', '無')}"
            if isinstance(v, dict) else f"- ❌ {v}"
            for v in violations
        ])

        actions_desc = "\n".join([
            f"- {a.get('character_name', '?')}（{a.get('emotional_state', '?')}）：{a.get('description', '')}"
            for a in actions
        ])

        original_narrative = original_result.get("narrative",
                             original_result.get("narrative_summary", ""))

        sections = {
            "previous_context": previous_context,
            "world_context": world_context,
            "violation_block": violation_block
        }
        allocated = self.context_manager.allocate(sections)

        correction_prompt = (
            f"## ⚠️ 法則強制修正指令 (CRITICAL — 最高優先級)\n"
            f"上一版敘事違反了以下世界法則，你必須修正。修正原則：\n"
            f"1. 違規角色的行動應被替換為合法的替代行動（不要簡單刪除）\n"
            f"2. 如法則定義了懲罰，違規者應在敘事中遭受該懲罰\n"
            f"3. 保留未違規部分的連貫性和文學質量\n\n"
            f"### 違規列表\n{allocated.get('violation_block', violation_block)}\n\n"
            f"### 原始敘事（需修正）\n{original_narrative}\n\n"
            f"## 場景設定（第{round_num}輪）\n位置：{scene.get('location', '?')}\n"
            f"氛圍：{scene.get('atmosphere', '?')}\n張力：{scene.get('tension_level', 0.5)}\n\n"
            f"## 導演指示\n{scene.get('narrative_direction','')}\n" \
                      f"## 角色行動\n{actions_desc}\n\n"
            f"## 前情摘要\n{allocated.get('previous_context', '')}\n\n"
            f"## 世界觀\n{allocated.get('world_context', '')}"
        )

        logger.info(f"法則強制回路：修正 {len(violations)} 個違規")
        return await async_call_llm(
            system_prompt=ROUND_NARRATIVE_SYSTEM_PROMPT,
            user_prompt=correction_prompt,
            model_tier=self.creative_tier,
            expect_json=True,
            temperature=0.5  # 修正時降低隨機性
        )

    async def generate_resolution(self, round_results: List[dict], profiles: List[dict],
                            world_context: str, scenario: dict) -> str:
        """結局生成 (異步版)"""
        rounds_summary = "\n".join([
            f"第{r.get('round_num', i+1)}輪：{r.get('narrative_summary', r.get('narrative', ''))[:200]}"
            for i, r in enumerate(round_results)
        ])
        chars_desc = ", ".join([p.get('name', '?') if isinstance(p, dict) else str(p) for p in profiles])
        prompt = f"你是小說結局寫作專家。\n\n核心衝突：{scenario.get('central_conflict', '')}\n" \
                f"故事問題：{scenario.get('story_question', '')}\n角色：{chars_desc}\n\n" \
                f"## 歷輪摘要\n{rounds_summary}\n\n## 世界觀\n{world_context[:500]}\n\n" \
                "請寫一段精彩的結局（300-600字），要：\n" \
                "1. 解決核心衝突（或刻意留下懸念）\n2. 每個主要角色都有交代\n3. 呼應開頭的伏筆"
        
        res = await async_call_llm(
            system_prompt="你是小說結局寫作專家。",
            user_prompt=prompt,
            model_tier=self.creative_tier,
            expect_json=False,
            temperature=0.8,
            max_tokens=2048
        )
        return res.get("content", "")
