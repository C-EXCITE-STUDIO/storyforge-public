import json
from typing import Dict, Any, List, Optional
from ...config import Config
from ...utils.logger import get_logger
from ...utils.llm_utils import async_call_llm

logger = get_logger('storyforge.agents.architect')

# 預製敘事結構模板
STRUCTURE_TEMPLATES = {
    "LINEAR": {
        "description": "單線線性推進（傳統三幕式）",
        "focus_pattern": lambda titles: titles  # 順序推進
    },
    "PARALLEL": {
        "description": "平行多線交替推進（如《三體》《冰與火之歌》）",
        "focus_pattern": lambda titles: [t for pair in zip(*[titles]*2) for t in pair][:len(titles)*2]
    },
    "NESTED": {
        "description": "套娃回收結構（如《雲圖》ABCDEF...FEDCBA）",
        "focus_pattern": lambda titles: titles + list(reversed(titles))
    },
    "BRAIDED": {
        "description": "編辮式多線交匯（多線最終在同一事件會合）",
        "focus_pattern": lambda titles: titles
    },
    # Phase 3：擴展結構類型
    "CONCEPT_DRIVEN": {
        "description": "科學概念驅動敘事，非角色驅動（如《三體》的物理學概念推動情節）",
        "focus_pattern": lambda titles: titles,
        "engine_hints": {
            "director_mode": "concept",       # DirectorAgent 從概念生成場景
            "no_fixed_protagonist": True,     # 無固定主角
            "scene_source": "scientific_concept",
        }
    },
    "NESTED_SYMMETRIC": {
        "description": "嵌套對稱結構（故事 A→B→C→D→E→F→E→D→C→B→A，如《雲圖》）",
        "focus_pattern": lambda titles: list(titles) + list(reversed(titles[:-1])),
        "engine_hints": {
            "scene_source": "symmetric_structure",     # 場景由對稱結構驅動
            "maintain_stack": True,           # Engine 維護故事堆疊
            "symmetry_position": True,        # 追蹤對稱位置
            "midpoint_break": True,           # 中斷點切換
        }
    },
    "POV_ROTATION": {
        "description": "POV 章節輪轉，信息隔離（如《冰與火之歌》的 POV 秔構）",
        "focus_pattern": lambda titles: titles * 3,  # 重複輪轉
        "engine_hints": {
            "scene_source": "character_pov",        # 場景由角色 POV 驅動
            "info_isolation": True,           # 每個 CharacterAgent 只有自己的信息
            "pov_rotation": True,             # 輪流分配章節
            "character_perspective": True,    # 場景從當前 POV 角色視角敘述
        }
    },
    "WORLD_AS_ENGINE": {
        "description": "生態/資源驅動敘事（如《沙丘》的香料資源映射到所有衝突層）",
        "focus_pattern": lambda titles: titles,
        "engine_hints": {
            "scene_source": "world_resource",        # 場景由世界資源驅動
            "world_driven": True,             # WorldAgent 成為主要敘事驅動
            "core_resource": True,            # 單一核心資源（水/能源/香料）
            "resource_to_conflict": True,     # 資源映射到所有衝突層
        }
    },
}


class NarrativeArchitect:
    """
    敘事建築師 (Narrative Architect) (異步版)
    ———————————————————————————————
    「上帝中的上帝」：負責全局敘事結構設計、時間線推進順序決策、
    以及跨線主題呼應的監督。
    """
    def __init__(self):
        self.model_tier = "TIER_0_REASONING"

    async def design_structure(self, storyline_configs: List[dict], thematic_spine: dict,
                         total_rounds_per_line: int = 5) -> dict:
        """設計全書的宏觀敘事結構。"""
        titles = [s.get("title", f"線{i}") for i, s in enumerate(storyline_configs)]
        eras = [s.get("era", "") for s in storyline_configs]

        system_prompt = """你是世界級小說結構設計師。根據多條時間線的設定和主題脊梁，
設計最佳的宏觀敘事結構。

你必須輸出有效的 JSON：
{
    "structure_type": "LINEAR|PARALLEL|NESTED|BRAIDED",
    "reasoning": "選擇此結構的理由",
    "focus_sequence": ["時間線標題按推進順序排列"],
    "thematic_checkpoints": [
        {"storyline": "時間線標題", "round": 3, "theme_to_emphasize": "主題名", "how": "如何體現"}
    ],
    "interlinks": [
        {"source": "來源線", "target": "目標線", "link_type": "CAUSAL|THEMATIC_ECHO|OBJECT_TRANSFER|REINCARNATION", "description": "描述"}
    ]
}"""

        user_prompt = (
            f"## 時間線列表\n"
            + "\n".join([f"- {t} (時代: {e})" for t, e in zip(titles, eras)])
            + f"\n\n## 主題脊梁\n主題: {thematic_spine.get('primary_theme', '')}\n"
            + f"子主題: {json.dumps(thematic_spine.get('sub_themes', []), ensure_ascii=False)}\n"
            + f"\n## 每條線的預計輪次: {total_rounds_per_line}"
        )

        result = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.7
        )

        if not result:
            # Fallback: 使用 PARALLEL 預設
            focus_seq = []
            for _ in range(total_rounds_per_line):
                focus_seq.extend(titles)
            result = {
                "structure_type": "PARALLEL",
                "reasoning": "Fallback: 默認平行交替推進",
                "focus_sequence": focus_seq,
                "thematic_checkpoints": [],
                "interlinks": []
            }

        return result

    async def decide_next_focus(self, storylines_progress: List[dict],
                          focus_sequence: List[str],
                          current_step: int,
                          tension_curves: Dict[str, List[float]]) -> dict:
        """決定下一段應該推進哪條時間線。"""
        # 嘗試按預設序列
        if current_step < len(focus_sequence):
            target = focus_sequence[current_step]
            return {
                "target_storyline": target,
                "reasoning": f"按預設結構序列推進第 {current_step + 1} 步",
                "suggested_tension": 0.5,
                "thematic_directive": ""
            }

        # 序列用完，動態決策
        system_prompt = """你是敘事結構調度器。根據各時間線的進度和張力曲線，決定下一步應推進哪條時間線。

輸出 JSON:
{
    "target_storyline": "時間線標題",
    "reasoning": "選擇理由",
    "suggested_tension": 0.7,
    "thematic_directive": "本輪應強調的主題"
}"""

        progress_desc = "\n".join([
            f"- {p['title']}: 已完成 {p['completed_rounds']}/{p['total_rounds']} 輪, "
            f"狀態: {p['status']}, 近期張力: {tension_curves.get(p['title'], [0.5])[-1:]}"
            for p in storylines_progress
        ])

        result = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=f"## 各線進度\n{progress_desc}",
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.6
        )

        if not result:
            # Fallback: 選最落後的線
            least_progress = min(storylines_progress, key=lambda p: p.get("completed_rounds", 0))
            result = {
                "target_storyline": least_progress["title"],
                "reasoning": "Fallback: 推進最落後的時間線",
                "suggested_tension": 0.5,
                "thematic_directive": ""
            }

        return result

    async def check_cross_storyline_interlinks(self, current_storyline: str,
                                          latest_narrative: str,
                                          interlinks: List[dict]) -> List[str]:
        """檢查本輪敘事是否觸發了任何跨線鏈結 (異步版)"""
        pending = [il for il in interlinks if not il.get("is_activated", False)]
        if not pending:
            return []

        interlink_desc = "\n".join([
            f"- ID: {il['id']} | {il['source']}→{il['target']} | "
            f"類型: {il['link_type']} | 條件: {il.get('trigger_condition', '任意相關')}"
            for il in pending
        ])

        system_prompt = """你是跨時間線因果鏈觀察者。分析最新敘事是否滿足了任何跨線鏈結的觸發條件。

輸出 JSON:
{
    "activated_ids": ["需要激活的鏈結 ID 列表"]
}"""

        result = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=f"## 當前時間線: {current_storyline}\n\n## 最新敘事\n{latest_narrative[:3000]}\n\n## 待觸發鏈結\n{interlink_desc}",
            model_tier=self.model_tier,
            expect_json=True,
            temperature=0.3
        )

        return result.get("activated_ids", []) if result else []
