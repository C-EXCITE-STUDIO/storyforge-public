import json
import asyncio
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Callable
from ..utils.logger import get_logger
from ..repositories.simulation_repository import SimulationRepository
from ..repositories.project_repository import ProjectRepository
from ..repositories.character_repository import CharacterRepository
from .narrative_coordinator import NarrativeCoordinator
from .evolution_service import EvolutionService
from .memory_engine import MemoryEngine
from .agents.character import CharacterAgent

logger = get_logger('storyforge.services.simulation_service')

class SimulationService:
    """編排完整模擬流程的高級服務 (Narrative Orchestration)"""
    def __init__(self, 
                 sim_repo: SimulationRepository,
                 proj_repo: ProjectRepository,
                 char_repo: CharacterRepository,
                 coordinator: NarrativeCoordinator,
                 evolution: EvolutionService,
                 memory: MemoryEngine,
                 causal_engine: Any = None):
        self.sim_repo = sim_repo
        self.proj_repo = proj_repo
        self.char_repo = char_repo
        self.coordinator = coordinator
        self.evolution = evolution
        self.memory = memory
        self.causal_engine = causal_engine
        self.characters: List[CharacterAgent] = []

    async def run_simulation(self, 
                            project_id: str, 
                            config: dict, 
                            progress_callback: Optional[Callable] = None) -> str:
        """執行完整的多輪模擬流程"""
        
        # 1. 初始化 Session
        session = self.sim_repo.create_session(project_id, config)
        logger.info(f"開始模擬 Session: {session.id}, Project: {project_id}")

        # 2. 生成場景配置 (Scenario Pitch)
        profiles = config.get("profiles", [])
        world_context = config.get("world_context", "")
        story_premise = config.get("story_premise", config.get("scenario", ""))
        total_rounds = config.get("total_rounds", config.get("num_rounds", 3))

        # If no profiles provided, load from DB
        if not profiles:
            db_profiles = self.char_repo.get_by_project(project_id)
            if db_profiles:
                profiles = [{
                    "name": p.name,
                    "identity": p.identity or "",
                    "beliefs": p.beliefs or [],
                    "long_term_goal": p.long_term_goal or "",
                    "ghost_wound": getattr(p, 'ghost_wound', None) or "",
                    "core_lie": getattr(p, 'core_lie', None) or "",
                    "external_want": getattr(p, 'external_want', None) or "",
                    "internal_need": getattr(p, 'internal_need', None) or "",
                    "arc_type": getattr(p, 'arc_type', None) or "",
                    "enneagram_type": getattr(p, 'enneagram_type', None) or "",
                    "status": p.status or "active",
                } for p in db_profiles]
                logger.info(f"Loaded {len(profiles)} profiles from DB for simulation")
            else:
                logger.warning("No profiles found for simulation")

        scenario = await self.coordinator.director.pitch_scenario(
            profiles, world_context, story_premise, total_rounds
        )
        
        # 3. 逐輪推演
        scenes = scenario.get("scenes", [])
        for i in range(total_rounds):
            round_num = i + 1
            scene_cfg = scenes[i] if i < len(scenes) else scenes[-1] if scenes else {}
            
            # --- 執行單輪演算 ---
            round_result = await self._step_simulation(session.id, round_num, scene_cfg, profiles, world_context)
            
            # --- 變異結算 ---
            mutation_results = await self.evolution.apply_round_mutations(
                project_id, round_result["narrative"], profiles
            )
            
            # --- 持久化本輪數據 ---
            self.sim_repo.add_round(session.id, {
                "round_num": round_num,
                "scene_config": scene_cfg,
                "actions": round_result["actions"],
                "narrative": round_result["narrative"],
                "key_developments": round_result["key_developments"],
                "tension_change": round_result["tension_change"]
            })
            
            # 更新 profiles 狀態以供下一輪使用
            profiles = mutation_results["updated_profiles"]
            
            # 更新 Session 狀態
            session.current_round_index = round_num
            session.profiles = json.dumps(profiles, ensure_ascii=False)
            self.sim_repo.db.commit()
            
            if progress_callback:
                progress_callback(round_num, total_rounds, round_result["narrative"])

        # 4. 生成結局 (Resolution)
        round_results = self.sim_repo.get_all_rounds(session.id)
        formatted_rounds = [
            {
                "round_num": r.round_num,
                "narrative_summary": r.narrative_summary,
                "key_developments": json.loads(r.key_developments or "[]")
            }
            for r in round_results
        ]
        
        char_prompts = [c.to_simulation_prompt() for c in self.characters]
        resolution = await self.coordinator.narrative.generate_resolution(
            formatted_rounds, char_prompts, world_context, scenario
        )

        session.status = "COMPLETED"
        session.updated_at = datetime.now(timezone.utc)
        self.sim_repo.db.commit()
        return session.id

    async def init_interactive_session(self,
                                     project_id: str,
                                     config: dict) -> str:
        """初始化一個交互式模擬會話"""
        session = self.sim_repo.create_session(project_id, config)

        # 載入角色 profiles（如果前端沒傳）
        profiles = config.get("profiles", [])
        if not profiles:
            db_profiles = self.char_repo.get_by_project(project_id)
            if db_profiles:
                profiles = [{
                    "name": p.name,
                    "identity": p.identity or "",
                    "beliefs": p.beliefs or [],
                    "long_term_goal": p.long_term_goal or "",
                    "ghost_wound": getattr(p, 'ghost_wound', None) or "",
                    "core_lie": getattr(p, 'core_lie', None) or "",
                    "external_want": getattr(p, 'external_want', None) or "",
                    "internal_need": getattr(p, 'internal_need', None) or "",
                    "arc_type": getattr(p, 'arc_type', None) or "",
                    "enneagram_type": getattr(p, 'enneagram_type', None) or "",
                    "status": p.status or "active",
                } for p in db_profiles]
                logger.info(f"init_interactive: loaded {len(profiles)} profiles from DB")

        # 構建 world_context（從圖譜或項目設定）
        world_context = config.get("world_context", "")
        if not world_context:
            from ..models.project import ProjectManager
            project = ProjectManager.get_project(project_id)
            if project and project.ontology:
                ont = project.ontology
                if isinstance(ont, dict):
                    entity_types = [t.get("name","") if isinstance(t,dict) else str(t) for t in ont.get("entity_types", [])]
                    world_context = f"世界觀實體類型: {', '.join(entity_types)}"
                    analysis = project.analysis_summary
                    if analysis:
                        world_context += f"\n背景: {analysis}"

        # 初始場景預判
        scenario = await self.coordinator.director.pitch_scenario(
            profiles,
            world_context,
            config.get("story_premise", config.get("author_intent", "")),
            config.get("total_rounds", config.get("rounds", 5))
        )
        session.scenario_config = json.dumps(scenario, ensure_ascii=False)
        session.profiles = json.dumps(profiles, ensure_ascii=False)
        session.world_context = world_context
        self.sim_repo.db.commit()

        return session.id

    async def step_interactive_round(self, 
                                   session_id: str, 
                                   director_interventions: Optional[dict] = None) -> dict:
        """執行交互式模擬的一步"""
        session = self.sim_repo.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        if session.status == "COMPLETED" or session.current_round_index >= session.total_rounds:
            raise ValueError("會話已完成")
        round_num = session.current_round_index + 1
        scenario = json.loads(session.scenario_config or "{}")
        scenes = scenario.get("scenes", [])
        scene_cfg = scenes[round_num - 1] if round_num <= len(scenes) else scenes[-1] if scenes else {}
        
        profiles = json.loads(session.profiles or "[]")
        world_context = session.world_context or ""
        
        # 應用導演干預
        if director_interventions:
            scene_cfg.update(director_interventions)

        # 1. 執行單輪演算
        round_result = await self._step_simulation(
            session_id, round_num, scene_cfg, profiles, world_context
        )
        
        # 2. 變異結算
        mutation_results = await self.evolution.apply_round_mutations(
            session.project_id, round_result["narrative"], profiles
        )
        
        # 3. 持久化
        self.sim_repo.add_round(session_id, {
            "round_num": round_num,
            "scene_config": scene_cfg,
            "actions": round_result["actions"],
            "narrative": round_result["narrative"],
            "key_developments": round_result["key_developments"],
            "tension_change": round_result["tension_change"]
        })
        
        # 4. 同步更新 SceneNode (用於 Cockpit 畫布)
        node_id = f"node_{session_id}_{round_num}"
        self.sim_repo.create_scene_node(node_id, {
            "project_id": session.project_id,
            "base_context": round_result["narrative"],
            "author_intent": scene_cfg.get("suggested_intent", {})
        })
        
        session.profiles = json.dumps(mutation_results["updated_profiles"], ensure_ascii=False)
        session.current_round_index = round_num
        if round_num >= session.total_rounds:
            session.status = "COMPLETED"
        session.updated_at = datetime.now(timezone.utc)
        self.sim_repo.db.commit()
        
        return {
            "round_num": round_num,
            "narrative": round_result["narrative"],
            "key_developments": round_result["key_developments"],
            "is_completed": session.status == "COMPLETED",
            "mutations": mutation_results
        }

    # --- Multi-Timeline & What-If ---
    async def create_what_if_branch(self, 
                                   session_id: str, 
                                   parent_round: int, 
                                   branch_premise: str) -> str:
        """從指定回合創建一個『如果...』的分支時間線"""
        session = self.sim_repo.get_session(session_id)
        if not session: raise ValueError("Session not found")
        
        branch_title = f"What-If: {branch_premise[:30]}..."
        storyline = self.sim_repo.create_storyline(session_id, branch_title, parent_round)
        
        # 繼承主線的世界觀與角色列表 (Phase 3)
        storyline.world_context_override = session.world_context
        storyline.active_characters = json.loads(session.profiles or "[]")
        
        logger.info(f"創建 What-If 分支: {storyline.id} 從輪次 {parent_round}, 前提: {branch_premise}")
        self.sim_repo.db.commit()
        return storyline.id

    async def step_storyline_round(self, 
                                  storyline_id: str, 
                                  director_interventions: Optional[dict] = None) -> dict:
        """執行特定故事線的一步演算"""
        storyline = self.sim_repo.get_storyline(storyline_id)
        if not storyline: raise ValueError("Storyline not found")
        
        session = self.sim_repo.get_session(storyline.session_id)
        round_num = storyline.current_round_index + 1
        
        profiles = json.loads(session.profiles or "[]")
        world_context = session.world_context or ""
        # 可以加入 storyline 專屬的 override
        
        scene_cfg = {"round": round_num, "focus": storyline.title}
        if director_interventions:
            scene_cfg.update(director_interventions)
            
        round_result = await self._step_simulation(
            session.id, round_num, scene_cfg, profiles, world_context
        )
        
        # 持久化故事線回合
        self.sim_repo.add_storyline_round(storyline_id, {
            "round_num": round_num,
            "scene_config": scene_cfg,
            "actions": round_result["actions"],
            "narrative": round_result["narrative"],
            "key_developments": round_result["key_developments"]
        })
        
        storyline.current_round_index = round_num
        self.sim_repo.db.commit()
        
        return {
            "storyline_id": storyline_id,
            "round_num": round_num,
            "narrative": round_result["narrative"]
        }

    async def _step_simulation(self,
                              session_id: str,
                              round_num: int,
                              scene_cfg: dict,
                              profiles: List[dict],
                              world_context: str) -> dict:
        """核心單輪演算 logic 封裝 (不含變異持久化)"""

        # 獲取上下文
        current_context = self.memory.build_context_window(self.sim_repo.db, session_id)

        # 如果 context 為空，從已有 rounds 構建摘要
        if not current_context.strip():
            existing_rounds = self.sim_repo.get_all_rounds(session_id)
            if existing_rounds:
                summaries = []
                for r in existing_rounds[-5:]:
                    narrative = r.narrative_summary or ""
                    if narrative:
                        summaries.append(f"第{r.round_num}輪摘要: {narrative[:200]}...")
                if summaries:
                    current_context = "【前情摘要】\n" + "\n".join(summaries)
        
        # 按需初始化角色代理
        if not self.characters:
            for p in profiles:
                self.characters.append(CharacterAgent(p.get("name", "?"), p))
        
        # 1. 獲取結構化因果上下文 (Phase 2)
        causal_context = ""
        if self.causal_engine:
            causal_context = self.causal_engine.build_causal_context(
                session_id=session_id,
                current_round=round_num - 1,
                max_events=10
            )
        
        # 2. 合併上下文
        full_context = f"{causal_context}\n\n[敘事現狀]\n{current_context}" if causal_context else current_context

        # 3. 獲取角色行動 (並行)
        actions = await self.coordinator.get_character_actions(
            profiles, self.characters,
            scene_cfg, full_context, world_context, round_num
        )
        
        # [NEW] 同步更新後的角色狀態回 profiles (Phase 4 Cleanup)
        updated_profiles = [c.to_dict() for c in self.characters]
        
        # 敘事生成
        round_result = await self.coordinator.draft_narrative(
            scene_cfg, list(actions), current_context, world_context, round_num, []
        )

        # --- 記錄敘事事件到 Memory Engine ---
        narrative = round_result.get("narrative", "")
        if not narrative.strip():
            raise ValueError("沒有生成敘事正文")
        if narrative:
            key_devs = round_result.get("key_developments", [])
            dev_text = "；".join(map(str,key_devs)) if key_devs else narrative[:150]
            evt = self.memory.log_event(
                self.sim_repo.db, session_id,
                event_type="NARRATIVE_TICK",
                content=f"[第{round_num}輪] {dev_text}"
            )
            evt.tier = "SHORT"

        # --- [NEW] 因果提取集成 (Phase 2) ---
        if self.causal_engine and narrative:
            logger.info(f"正在第 {round_num} 輪提取因果分析...")
            await self.causal_engine.extract_and_store(
                session_id=session_id,
                narrative=narrative,
                round_num=round_num,
                source_type="ROUND",
                source_id=f"rnd_{round_num}"
            )
        
        return {
            "narrative": narrative,
            "actions": actions,
            "updated_profiles": updated_profiles,
            "key_developments": round_result.get("key_developments", []),
            "tension_change": round_result.get("tension_change", 0.0)
        }
