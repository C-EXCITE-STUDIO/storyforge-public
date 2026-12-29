"""棱鏡狀態機：管理意識折射的完整生命週期

ConsciousnessPrismFactory — 心理學棱鏡敘事架構核心控制器

設計文件：~/.gstack/projects/StoryForge/seaneo-master-design-20260406-220000.md
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from ..utils.logger import get_logger
from ..models.database import (
    SessionLocal, SimulationSessionDB, SimulationRoundDB,
    ConsciousnessProjectionDB, ForeshadowingDB,
    CharacterProfileDB,
)
from .agents.consciousness import ConsciousnessAgent, ProjectionAgent
from .schemas.story_models import Foreshadowing

logger = get_logger('storyforge.consciousness_prism')


class PrismSessionState:
    """內存中的棱鏡 session 狀態"""

    def __init__(self, session_id: str, consciousness: ConsciousnessAgent,
                 host_profiles: List[dict], world_context: str,
                 rounds_per_projection: int = 3,
                 story_premise: str = "",
                 narrative_style: dict = None,
                 project_id: str = "",
                 graph_id: str = ""):
        self.session_id = session_id
        self.consciousness = consciousness
        self.host_profiles = host_profiles
        self.world_context = world_context
        self.rounds_per_projection = rounds_per_projection
        self.story_premise = story_premise
        self.narrative_style = narrative_style or {}
        self.project_id = project_id
        self.graph_id = graph_id

        # 運行時狀態
        self.active_projection: Optional[ProjectionAgent] = None
        self.projection_round_index = 0
        self.total_projections_completed = 0
        self.all_narratives: List[str] = []


class ConsciousnessPrismFactory:
    """棱鏡狀態機：管理意識折射的完整生命週期

    負責：
    - 創建/恢復棱鏡 session
    - 管理主角的 ConsciousnessAgent 狀態
    - 創建/回收 ProjectionAgent
    - 光譜完整性檢查
    - 鏡面碎裂檢測
    - 記憶碎片提取與吸收
    """

    # 每層對應的折射軸
    LAYER_AXES = {
        0: ["CONTROL"],         # 初瀾層
        1: ["FORGETTING"],      # 折映層
        2: ["ATTACHMENT"],      # 溺夢層
        3: ["ACCEPTANCE"],      # 通透層
    }

    # 層級名稱
    LAYER_NAMES = ["初瀾", "折映", "溺夢", "通透"]

    # 光譜完整性閾值
    AXIS_COMPLETE_THRESHOLD = 0.7

    # 鏡面碎裂閾值
    ARC_COMPLETE_THRESHOLD = 0.8
    TENSION_SHATTER_THRESHOLD = 0.9

    # 我式文體範例（Phase 1：純文學片段，無元說明）
    WOSHI_STYLE_SAMPLE = """她醒得很慢。
像意識爬過舊地毯上的線團，
每一根都記得她在夢裏叫過誰的名字，
但沒有一個被聽見。
窗外是水光，像天台反射的鏡片，
碎了一地，沒響。

她從沙發上坐起時，
發現地上多了一雙鞋，
不是她的，不是任何她能回憶起的。
鞋面乾淨，像從不沾地，
但鞋底滿是灰。

她不穿鞋，
只是走進廚房，擰開水龍頭，
水沒響。
她用指尖試了試，
冷得像隔了幾年。

桌上有紙條，
沒字。
她盯着它看了五分鐘，
第六分鐘時，她忽然覺得頭有點晃，
像有人從她身體裏抽走了那張紙。

她去照鏡子。
鏡子裏的她正在走近，
但她沒有動。
那人越來越近，
直到整張臉貼在鏡面上，
然後閉了眼。

她走出門前，回頭看了看那面鏡子，
鏡子空了。
但水龍頭還在響。

走廊盡頭傳來一個聲音。
不是耳朵聽見的，
是腳背聽見的。

那聲音說："你不是第一次來。"

她點頭，
像答應了一件本不該由她答應的事。"""

    def __init__(self, engine):
        self.engine = engine
        self._prism_sessions: Dict[str, PrismSessionState] = {}

    async def init_session(
        self,
        consciousness_profile: dict,
        host_profiles: List[dict],
        world_context: str,
        story_premise: str = "",
        rounds_per_projection: int = 3,
        narrative_style: dict = None,
        project_id: str = "",
        graph_id: str = "",
    ) -> str:
        """初始化棱鏡 session

        AD-2: 不走 engine.init_simulation_session()，直接創建 SimulationSessionDB。
        structure_type="PRISM" 僅作標記。
        """
        session_id = f"sim_{uuid.uuid4().hex[:8]}"

        # 創建 ConsciousnessAgent（主角）
        consciousness = ConsciousnessAgent(
            name=consciousness_profile.get("name", "主角"),
            source_profile=consciousness_profile,
        )

        # P3: 預載入已有的 meta_knowledge（跨循環記憶延續）
        if project_id:
            with SessionLocal() as db:
                profile = db.query(CharacterProfileDB).filter_by(
                    project_id=project_id,
                    name=consciousness.name
                ).first()
                if profile and profile.meta_knowledge:
                    consciousness.accumulated_fragments = profile.meta_knowledge
                    logger.info(
                        f"[PrismFactory] 預載入 meta_knowledge："
                        f"{len(profile.meta_knowledge)} fragments"
                    )
                if profile and profile.perceptions:
                    consciousness.perceptions = profile.perceptions
                    logger.info(
                        f"[PrismFactory] 預載入 perceptions："
                        f"{len(profile.perceptions)} entries"
                    )

        # AD-2: 直接創建 SimulationSessionDB
        with SessionLocal() as db:
            session = SimulationSessionDB(
                id=session_id,
                project_id=project_id,
                graph_id=graph_id,
                scenario_config="{}",
                rounds_config="[]",
                profiles=json.dumps(host_profiles, ensure_ascii=False),
                world_context=world_context,
                story_premise=story_premise,
                total_rounds=rounds_per_projection * sum(len(axes) for axes in self.LAYER_AXES.values()),
                current_round_index=0,
                tension_curve="[]",
                current_context="",
                initial_foreshadowings="[]",
                narrative_style=narrative_style or {"pov": "第一人稱", "prose": "我式文體", "pacing": "心理與意境並重",
                                                "prose_sample": self.WOSHI_STYLE_SAMPLE,
                                                "tone_keywords": ["殘像", "偏移"]},
                status="RUNNING",
            )
            db.add(session)

            # 創建 ConsciousnessProjectionDB
            cp_id = f"cp_{uuid.uuid4().hex[:8]}"
            cp = ConsciousnessProjectionDB(
                id=cp_id,
                session_id=session_id,
                consciousness_name=consciousness.name,
                lucidity=consciousness.lucidity,
                current_layer=consciousness.current_layer,
                spectrum=json.dumps(consciousness.spectrum),
                accumulated_fragments=json.dumps(consciousness.accumulated_fragments),
                rounds_per_projection=rounds_per_projection,
                projection_round_index=0,
                total_projections_completed=0,
                host_profiles=json.dumps(host_profiles, ensure_ascii=False),
                story_premise=story_premise,
                narrative_style=json.dumps(narrative_style or {}, ensure_ascii=False),
            )
            db.add(cp)
            db.commit()

        # 內存狀態
        state = PrismSessionState(
            session_id=session_id,
            consciousness=consciousness,
            host_profiles=host_profiles,
            world_context=world_context,
            rounds_per_projection=rounds_per_projection,
            story_premise=story_premise,
            narrative_style=narrative_style,
            project_id=project_id,
            graph_id=graph_id,
        )
        self._prism_sessions[session_id] = state

        logger.info(
            f"[PrismFactory] 初始化棱鏡 session: {session_id}, "
            f"主角={consciousness.name}, 宿主數={len(host_profiles)}, "
            f"每化身{rounds_per_projection}輪"
        )
        return session_id

    def _get_state(self, session_id: str) -> PrismSessionState:
        """獲取內存中的 session 狀態，不存在則從 DB 恢復"""
        if session_id in self._prism_sessions:
            return self._prism_sessions[session_id]
        raise ValueError(f"Prism session {session_id} not found in memory. Call init_session first.")

    async def step_cycle(self, session_id: str) -> dict:
        """推進一個完整的化身篇章

        流程：選軸 → 創建投影 → 運行 rounds → 碎裂檢測 → 吸收碎片 → 光譜檢查 → 存檔
        """
        state = self._get_state(session_id)
        consciousness = state.consciousness

        # === 1. 選擇下一個折射軸 ===
        next_axis = self._pick_next_axis(consciousness)
        if next_axis is None:
            # 所有層級已完成
            return await self._finalize_session(session_id, state)

        # === 2. 選擇宿主 ===
        host_profile = self._pick_host(state.host_profiles, next_axis)
        if not host_profile:
            logger.warning(f"[PrismFactory] 無可用宿主 profile，跳過折射軸 {next_axis}")
            return {
                "status": "SKIPPED",
                "reason": "no_host",
                "refraction_axis": next_axis,
                "lucidity": consciousness.lucidity,
                "layer": consciousness.current_layer,
            }

        # === 3. 創建投影 ===
        projection = consciousness.create_projection(host_profile, next_axis)
        state.active_projection = projection
        state.projection_round_index = 0

        # 將投影直接 append 到 engine.characters（不走 add_character）
        self.engine.characters.append(projection)
        logger.info(
            f"[PrismFactory] 創建投影：宿主={projection.name}, "
            f"折射軸={next_axis}, memory_leak={projection.memory_leak:.2f}"
        )

        # === 4. 運行 rounds ===
        cycle_narratives = []
        mirror_shattered = False
        shatter_reason = ""

        with SessionLocal() as db:
            session = db.query(SimulationSessionDB).filter_by(id=session_id).first()
            if not session:
                raise ValueError(f"Session {session_id} not found in DB")

            # 重建伏筆
            fs_dbs = db.query(ForeshadowingDB).filter_by(
                session_id=session_id, is_triggered=False
            ).all()
            foreshadowings = [
                Foreshadowing(id=f.id, description=f.description,
                              trigger_condition=f.trigger_condition)
                for f in fs_dbs
            ]

            for round_idx in range(state.rounds_per_projection):
                state.projection_round_index = round_idx + 1
                round_num = session.current_round_index + 1

                # 場景配置：棱鏡模式用簡化配置
                scene_cfg = {
                    "atmosphere": self._layer_atmosphere(consciousness.current_layer),
                    "tension_level": self._escalating_tension(round_idx, state.rounds_per_projection),
                    "trigger_event": f"主角在{self.LAYER_NAMES[consciousness.current_layer]}層的{next_axis}折射",
                }

                # 復用引擎的核心輪次推演
                try:
                    res = await self.engine._execute_simulation_round(
                        db, session, round_num, scene_cfg, foreshadowings
                    )
                    db.commit()
                except Exception as e:
                    logger.error(f"[PrismFactory] 輪次 {round_num} 失敗: {e}")
                    break

                narrative = res.get("narrative", "")
                cycle_narratives.append(narrative)

                # === 5. 碎裂檢測 ===
                mutations = res.get("mutations", {})
                char_mutations = mutations.get("character_mutations", [])

                # 檢查投影的變異結果
                projection_mut = None
                for cm in char_mutations:
                    if cm.get("name") == projection.name:
                        projection_mut = cm
                        break

                shattered, reason = self._check_mirror_shatter(
                    projection, projection_mut,
                    res.get("tension_change", 0.0),
                    scene_cfg.get("tension_level", 0.5),
                )

                if shattered:
                    mirror_shattered = True
                    shatter_reason = reason
                    logger.info(
                        f"[PrismFactory] 鏡面碎裂！宿主={projection.name}, "
                        f"原因={reason}, 第{round_idx+1}輪"
                    )
                    break

                # 宿主身份崩潰檢測
                if not projection.host_identity_intact:
                    mirror_shattered = True
                    shatter_reason = "宿主身份崩潰（主角的記憶完全覆蓋）"
                    logger.info(f"[PrismFactory] 宿主身份崩潰：{projection.name}")
                    break

        # === 6. 提取記憶碎片並吸收 ===
        combined_narrative = "\n\n".join(cycle_narratives)
        fragment = await self._extract_fragment(
            consciousness, next_axis, combined_narrative,
            mirror_shattered, shatter_reason
        )
        if fragment:
            consciousness.absorb_fragment(fragment)
            logger.info(
                f"[PrismFactory] 吸收碎片：軸={next_axis}, "
                f"深度={fragment.get('depth', 0):.2f}"
            )

        # === 6b. 提取主觀感知 ===
        perception = await self._extract_perceptions(
            consciousness, next_axis, combined_narrative,
            projection.name, mirror_shattered, shatter_reason
        )
        consciousness.perceptions.append(perception)
        logger.info(
            f"[PrismFactory] 感知提取：宿主={projection.name}, "
            f"身份模糊={perception.get('identity_blur', 0):.2f}"
        )

        # === 7. 移除投影 ===
        if projection in self.engine.characters:
            self.engine.characters.remove(projection)
        state.active_projection = None
        state.total_projections_completed += 1

        # === 8. 光譜檢查 → 可能推進層級 ===
        layer_advanced = False
        if self.check_spectrum(consciousness):
            old_layer = consciousness.current_layer
            consciousness.advance_layer()
            layer_advanced = True
            logger.info(
                f"[PrismFactory] 層級推進！{self.LAYER_NAMES[old_layer]} → "
                f"{self.LAYER_NAMES[consciousness.current_layer]}, "
                f"lucidity={consciousness.lucidity:.2f}"
            )

        # === 9. 生成海灘過渡敘事 ===
        beach_transition = ""
        if mirror_shattered:
            beach_transition = await self._generate_beach_transition(
                consciousness, combined_narrative
            )

        # === 10. 持久化狀態 ===
        self._save_state(session_id, consciousness, state)

        # 記錄所有敘事
        state.all_narratives.extend(cycle_narratives)

        result = {
            "status": "COMPLETED" if consciousness.lucidity >= 1.0 else "RUNNING",
            "refraction_axis": next_axis,
            "host_name": projection.name,
            "mirror_shattered": mirror_shattered,
            "shatter_reason": shatter_reason if mirror_shattered else "",
            "narrative": combined_narrative,
            "beach_transition": beach_transition,
            "fragment": fragment,
            "lucidity": consciousness.lucidity,
            "layer": consciousness.current_layer,
            "layer_name": self.LAYER_NAMES[consciousness.current_layer],
            "layer_advanced": layer_advanced,
            "spectrum": consciousness.spectrum,
            "total_projections": state.total_projections_completed,
            "is_final": consciousness.lucidity >= 1.0,
        }

        return result

    def _pick_next_axis(self, consciousness: ConsciousnessAgent) -> Optional[str]:
        """選擇下一個未完成的折射軸"""
        current_axes = self.LAYER_AXES.get(consciousness.current_layer, [])
        for axis in current_axes:
            depth = consciousness.spectrum.get(axis, 0.0)
            if depth < self.AXIS_COMPLETE_THRESHOLD:
                return axis

        # 當前層已完成，嘗試推進
        if consciousness.current_layer < 3:
            # 自動推進層級
            consciousness.advance_layer()
            return self._pick_next_axis(consciousness)

        # 所有層級都完成
        return None

    def _pick_host(self, host_profiles: List[dict], axis: str) -> Optional[dict]:
        """為折射軸選擇最合適的宿主

        Phase 1: 簡單匹配 — 找有匹配折射軸標記的宿主，否則按順序取
        """
        # 嘗試找有 refraction_axis 標記的宿主
        for p in host_profiles:
            if p.get("refraction_axis") == axis:
                return p

        # 按順序取第一個未使用的
        for p in host_profiles:
            if p:
                return p

        return None

    def _check_mirror_shatter(
        self,
        projection: ProjectionAgent,
        mutation_result: Optional[dict],
        tension_change: float,
        scene_tension: float,
    ) -> tuple:
        """鏡面碎裂檢測

        三個觸發條件（滿足任一）：
        1. arc_progress >= 0.8
        2. tension >= 0.9
        3. would_never 邊界被突破
        """
        # 條件 1: 敘事弧完成
        if mutation_result:
            arc_progress = mutation_result.get("arc_progress", "")
            if isinstance(arc_progress, (int, float)) and arc_progress >= self.ARC_COMPLETE_THRESHOLD:
                return True, f"敘事弧完成度 {arc_progress:.1%}"

            # 條件 3: would_never 邊界突破
            boundary_broken = mutation_result.get("boundary_broken", "")
            if boundary_broken:
                return True, f"行為底線突破：{boundary_broken}"

        # 條件 2: 張力極值
        if scene_tension >= self.TENSION_SHATTER_THRESHOLD:
            return True, f"場景張力達到極值 {scene_tension:.2f}"

        # 宿主身份崩潰
        if projection.memory_leak >= 0.9:
            projection.host_identity_intact = False
            return True, "主角的記憶滲透導致宿主身份崩潰"

        return False, ""

    async def _extract_fragment(
        self,
        consciousness: ConsciousnessAgent,
        refraction_axis: str,
        narrative: str,
        shattered: bool,
        shatter_reason: str,
    ) -> dict:
        """從化身經歷中提取記憶碎片"""
        from ..utils.llm_utils import async_call_llm

        prompt = f"""分析以下敘事，提取主角在意識折射「{refraction_axis}」中獲得的記憶碎片。

主角的當前狀態：
- 層級：{self.LAYER_NAMES[consciousness.current_layer]}（第{consciousness.current_layer}層）
- lucidity：{consciousness.lucidity:.2f}
- 鏡面是否碎裂：{"是（" + shatter_reason + "）" if shattered else "否"}

敘事內容：
{narrative[-2000:]}

請以 JSON 返回：
{{
    "memory": "一句話描述主角學到的東西（用主角的第一人稱）",
    "depth": 0.3,
    "refraction_axis": "{refraction_axis}",
    "emotional_imprint": "情感印記（如：恐懼、釋然、困惑）"
}}

depth 是 0.1-1.0 的浮點數，表示這次經歷對主角的衝擊深度。鏡面碎裂時 depth 應更高。
只返回 JSON，不要其他文字。"""

        try:
            result = await async_call_llm(
                user_prompt=prompt,
                expect_json=True,
                max_tokens=200,
                temperature=0.7,
            )
            if isinstance(result, dict) and "memory" in result:
                return {
                    "refraction_axis": refraction_axis,
                    "memory": result.get("memory", ""),
                    "depth": float(result.get("depth", 0.3)),
                    "emotional_imprint": result.get("emotional_imprint", ""),
                    "shattered": shattered,
                    "shatter_reason": shatter_reason if shattered else "",
                }
        except Exception as e:
            logger.warning(f"[PrismFactory] 碎片提取失敗，使用 fallback: {e}")

        # Fallback: 基於規則的碎片
        return {
            "refraction_axis": refraction_axis,
            "memory": f"在{refraction_axis}的折射中，主角經歷了一段模糊的體驗",
            "depth": 0.5 if shattered else 0.3,
            "emotional_imprint": "模糊",
            "shattered": shattered,
            "shatter_reason": shatter_reason if shattered else "",
        }

    async def _extract_perceptions(
        self,
        consciousness: ConsciousnessAgent,
        refraction_axis: str,
        narrative: str,
        host_name: str,
        shattered: bool,
        shatter_reason: str,
    ) -> dict:
        """從化身經歷中提取主角的主觀感知"""
        from ..utils.llm_utils import async_call_llm

        prompt = f"""分析以下敘事，提取主角在宿主「{host_name}」體中的主觀感知。

主角的當前狀態：
- 層級：{self.LAYER_NAMES[consciousness.current_layer]}（第{consciousness.current_layer}層）
- lucidity：{consciousness.lucidity:.2f}
- 折射軸：{refraction_axis}
- 鏡面是否碎裂：{"是（" + shatter_reason + "）" if shattered else "否"}

敘事內容：
{narrative[-2000:]}

請以 JSON 返回主角的主觀感知：
{{
    "sensory_imprint": "主角在這次化身中感受到的核心感官印象（如：聲音、溫度、觸感）",
    "emotional_resonance": "主角對宿主經歷的情感共鳴（如：似曾相識的悲傷、陌生的喜悅）",
    "identity_blur": 0.3,
    "key_perception": "一句話描述主角通過宿主眼睛看到的最重要的事物"
}}

identity_blur 是 0.0-1.0 的浮點數，表示主角的自我意識與宿主身份的模糊程度。
只返回 JSON，不要其他文字。"""

        try:
            result = await async_call_llm(
                user_prompt=prompt,
                expect_json=True,
                max_tokens=200,
                temperature=0.7,
            )
            if isinstance(result, dict) and "key_perception" in result:
                return {
                    "refraction_axis": refraction_axis,
                    "host_name": host_name,
                    "layer": consciousness.current_layer,
                    "sensory_imprint": result.get("sensory_imprint", ""),
                    "emotional_resonance": result.get("emotional_resonance", ""),
                    "identity_blur": float(result.get("identity_blur", 0.3)),
                    "key_perception": result.get("key_perception", ""),
                    "shattered": shattered,
                }
        except Exception as e:
            logger.warning(f"[PrismFactory] 感知提取失敗，使用 fallback: {e}")

        return {
            "refraction_axis": refraction_axis,
            "host_name": host_name,
            "layer": consciousness.current_layer,
            "sensory_imprint": "模糊的感官殘留",
            "emotional_resonance": "難以分辨的共鳴",
            "identity_blur": consciousness.lucidity * 0.5,
            "key_perception": f"在{host_name}的折射中，主角感受到一段模糊的體驗",
            "shattered": shattered,
        }

    async def _generate_beach_transition(
        self, consciousness: ConsciousnessAgent, narrative: str
    ) -> str:
        """生成海灘過渡敘事"""
        from ..utils.llm_utils import async_call_llm

        prompt = f"""場景：主角的化身在{self.LAYER_NAMES[consciousness.current_layer]}層經歷了鏡面碎裂。
主角回到旅程的起點。
她的意識中帶回了新的記憶碎片。

當前 lucidity: {consciousness.lucidity}
已收集碎片: {len(consciousness.accumulated_fragments)}

請生成 200-300 字的海灘過渡段，描述：
1. 碎裂的瞬間感受
2. 回到海灘的孤獨
3. 碎片沉入意識的感覺
使用「我式文體」：第一人稱，視角模糊。讀者不確定「我」是誰。"""

        try:
            result = await async_call_llm(
                user_prompt=prompt,
                expect_json=False,
                max_tokens=500,
                temperature=0.8,
            )
            return result.get("content", "")
        except Exception as e:
            logger.warning(f"[PrismFactory] 海灘過渡生成失敗: {e}")
            return "我回到了起點，帶著一段陌生的記憶。"

    def check_spectrum(self, consciousness: ConsciousnessAgent) -> bool:
        """檢查當前層的光譜是否完整（所有折射軸探索深度 >= 0.7）"""
        current_axes = self.LAYER_AXES.get(consciousness.current_layer, [])
        if not current_axes:
            return False
        for axis in current_axes:
            if consciousness.spectrum.get(axis, 0.0) < self.AXIS_COMPLETE_THRESHOLD:
                return False
        return True

    def _save_state(self, session_id: str, consciousness: ConsciousnessAgent,
                    state: PrismSessionState):
        """將 ConsciousnessAgent 狀態序列化到 ConsciousnessProjectionDB"""
        try:
            with SessionLocal() as db:
                cp = db.query(ConsciousnessProjectionDB).filter_by(
                    session_id=session_id
                ).first()
                if cp:
                    cp.lucidity = consciousness.lucidity
                    cp.current_layer = consciousness.current_layer
                    cp.spectrum = json.dumps(consciousness.spectrum, ensure_ascii=False)
                    cp.accumulated_fragments = json.dumps(
                        consciousness.accumulated_fragments, ensure_ascii=False
                    )
                    cp.projection_round_index = state.projection_round_index
                    cp.total_projections_completed = state.total_projections_completed
                    cp.updated_at = datetime.utcnow()
                    db.commit()
                    # --- P3: 持久化 meta_knowledge 到 CharacterProfileDB ---
                    cp_meta = db.query(ConsciousnessProjectionDB).filter_by(
                        session_id=session_id
                    ).first()
                    if cp_meta:
                        profile = db.query(CharacterProfileDB).filter_by(
                            project_id=state.project_id,
                            name=cp_meta.consciousness_name
                        ).first()
                        if profile:
                            profile.meta_knowledge = consciousness.accumulated_fragments
                            profile.perceptions = consciousness.perceptions
                            logger.info(
                                f"[PrismFactory] meta_knowledge + perceptions 已持久化："
                                f"{len(consciousness.accumulated_fragments)} fragments, "
                                f"{len(consciousness.perceptions)} perceptions"
                            )

                    logger.info(
                        f"[PrismFactory] 狀態已保存：session={session_id}, "
                        f"layer={consciousness.current_layer}, "
                        f"lucidity={consciousness.lucidity:.2f}"
                    )
        except Exception as e:
            logger.error(f"[PrismFactory] 狀態保存失敗: {e}")

    def _load_state(self, db, session_id: str) -> Optional[PrismSessionState]:
        """從 ConsciousnessProjectionDB 恢復 PrismSessionState"""
        cp = db.query(ConsciousnessProjectionDB).filter_by(
            session_id=session_id
        ).first()
        if not cp:
            return None

        # 恢復 ConsciousnessAgent
        session = db.query(SimulationSessionDB).filter_by(id=session_id).first()

        # P3: 優先從 CharacterProfileDB 讀取長期持久化數據
        fragments = json.loads(cp.accumulated_fragments or "[]")
        perceptions = []
        if session and session.project_id:
            profile = db.query(CharacterProfileDB).filter_by(
                project_id=session.project_id,
                name=cp.consciousness_name
            ).first()
            if profile and profile.meta_knowledge:
                fragments = profile.meta_knowledge
                logger.info(
                    f"[PrismFactory] 從 CharacterProfileDB 載入 meta_knowledge："
                    f"{len(fragments)} fragments"
                )
            if profile and profile.perceptions:
                perceptions = profile.perceptions
                logger.info(
                    f"[PrismFactory] 從 CharacterProfileDB 載入 perceptions："
                    f"{len(perceptions)} entries"
                )

        consciousness_data = {
            "name": cp.consciousness_name,
            "ghost_wound": "",  # 從 session.world_context 或獨立存儲恢復
            "core_lie": "",
            "lucidity": cp.lucidity,
            "current_layer": cp.current_layer,
            "spectrum": json.loads(cp.spectrum or "{}"),
            "accumulated_fragments": fragments,
            "perceptions": perceptions,
        }
        consciousness = ConsciousnessAgent.from_dict(consciousness_data)
        if not session:
            return None

        state = PrismSessionState(
            session_id=session_id,
            consciousness=consciousness,
            host_profiles=json.loads(cp.host_profiles or "[]"),
            world_context=session.world_context or "",
            rounds_per_projection=cp.rounds_per_projection,
            story_premise=cp.story_premise or "",
            narrative_style=json.loads(cp.narrative_style or "{}"),
            project_id=session.project_id or "",
            graph_id=session.graph_id or "",
        )
        state.projection_round_index = cp.projection_round_index
        state.total_projections_completed = cp.total_projections_completed

        # 註冊到內存
        self._prism_sessions[session_id] = state
        return state

    async def get_status(self, session_id: str) -> dict:
        """查詢棱鏡 session 狀態"""
        try:
            state = self._get_state(session_id)
        except ValueError:
            with SessionLocal() as db:
                state = self._load_state(db, session_id)
            if not state:
                return {"error": f"Prism session {session_id} not found"}

        c = state.consciousness
        return {
            "session_id": session_id,
            "consciousness_name": c.name,
            "lucidity": c.lucidity,
            "current_layer": c.current_layer,
            "layer_name": self.LAYER_NAMES[c.current_layer],
            "spectrum": c.spectrum,
            "total_fragments": len(c.accumulated_fragments),
            "total_projections_completed": state.total_projections_completed,
            "has_active_projection": state.active_projection is not None,
            "active_projection_name": (
                state.active_projection.name if state.active_projection else None
            ),
            "active_refraction_axis": (
                state.active_projection.refraction_axis
                if state.active_projection else None
            ),
            "is_completed": c.lucidity >= 1.0,
        }

    async def _finalize_session(self, session_id: str, state: PrismSessionState) -> dict:
        """完成所有 4 層，生成最終融合敘事"""
        from ..utils.llm_utils import async_call_llm

        consciousness = state.consciousness

        # 生成最終融合敘事
        fragments_summary = "\n".join(
            f"- {f.get('refraction_axis', '?')}: {f.get('memory', '')}"
            for f in consciousness.accumulated_fragments
        )

        prompt = f"""主角完成了所有四層折射。

已收集的記憶碎片：
{fragments_summary}

lucidity: {consciousness.lucidity}
光譜: {consciousness.spectrum}

請生成 500-800 字的最終融合段。主角重新理解自身經歷。
她理解了：每一個折射都是她自己的一部分。

使用「我式文體」：第一人稱，視角最終統一。語氣帶有通透感和淡淡的哀傷。"""

        try:
            result = await async_call_llm(
                user_prompt=prompt,
                expect_json=False,
                max_tokens=1200,
                temperature=0.8,
            )
            final_narrative = result.get("content", "")
        except Exception as e:
            logger.warning(f"[PrismFactory] 最終融合敘事生成失敗: {e}")
            final_narrative = "光譜完整了。我看到了所有的顏色，它們都是我。"

        # 更新 DB 狀態
        with SessionLocal() as db:
            session = db.query(SimulationSessionDB).filter_by(id=session_id).first()
            if session:
                session.status = "COMPLETED"
                session.updated_at = datetime.utcnow()
                db.commit()

        self._save_state(session_id, consciousness, state)

        return {
            "status": "COMPLETED",
            "lucidity": consciousness.lucidity,
            "layer": consciousness.current_layer,
            "layer_name": self.LAYER_NAMES[consciousness.current_layer],
            "spectrum": consciousness.spectrum,
            "total_projections": state.total_projections_completed,
            "final_narrative": final_narrative,
            "is_final": True,
        }

    # === 工具方法 ===

    def _layer_atmosphere(self, layer: int) -> str:
        """每層的氛圍"""
        return {
            0: "水面初瀾，光線穿透海面，一切朦朧而新奇",
            1: "折映之光，景象扭曲，記憶與現實交錯",
            2: "溺夢深淵，黑暗中漂浮，失去自我邊界",
            3: "通透之光，一切清晰，自我與他者融合",
        }.get(layer, "未知水域")

    def _escalating_tension(self, round_idx: int, total_rounds: int) -> float:
        """每輪遞增的張力"""
        base = 0.3
        step = 0.5 / max(total_rounds, 1)
        return min(base + step * (round_idx + 1), 0.95)
