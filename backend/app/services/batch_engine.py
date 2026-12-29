import json
import time
import asyncio
import traceback
from typing import List, Dict, Any
from ..utils.logger import get_logger
from .drafting_service import DraftingService
from .simulation_service import SimulationService
from .schemas.story_models import AuthorIntent
from .agents.director import DirectorAgent
from ..models.database import SessionLocal

logger = get_logger('storyforge.batch_engine')

class BatchOutlineEngine:
    """上帝視角大綱推演批處理引擎 (上帝視角 v3.5 - 服務化架構)"""
    
    def __init__(self, project_id: str = "batch_project"):
        self.project_id = project_id
        self.drafting = DraftingService()
        self.director = DirectorAgent()
        self.character_states = {} # 角色 BGM 與狀態
        self.world_states = []     # 事實庫
        self.world_clocks = {}     # 危機時鐘
        self.world_laws = []       # 世界公理 (Hard Rules)
        self.relationships = {}    # 情感矩陣
        self.story_props = {}      # 伏筆與道具
        self.global_world_rules = ""

    def load_project_context(self, db: Session):
        """從數據庫加載完整的項目背景與規則"""
        from ..repositories.project_repository import ProjectRepository
        repo = ProjectRepository(db)
        project = repo.get_by_id(self.project_id)
        if project:
            self.global_world_rules = project.global_world_rules or ""
            logger.info(f"BatchEngine: 已加載項目 {self.project_id} 的世界規則 (長度: {len(self.global_world_rules)})")
        
    def add_character(self, name: str, bgm_profile: dict):
        self.character_states[name] = {
            "identity": bgm_profile.get("identity", bgm_profile.get("base_identity", "")),
            "archetype": bgm_profile.get("archetype", ""),
            "core_desire": bgm_profile.get("core_desire", ""),
            "beliefs": bgm_profile.get("beliefs", []),
            "current_motive": bgm_profile.get("current_motive", ""),
            "status": bgm_profile.get("status", "正常"),
            "profile": bgm_profile # 完整的 profile 數據存儲供 DraftingService 使用
        }

    async def run_outline(self, outline: List[Dict]) -> Dict:
        """運行完整的大綱並輸出上帝視角報告"""
        logger.info(f"開始執行 3.5 批處理大綱，共 {len(outline)} 章...")
        
        final_story_chapters = []
        final_pitches = []
        
        # 轉換為 DraftingService 需要的格式
        char_list = [{"name": n, "profile": s["profile"]} for n, s in self.character_states.items()]
        
        for chapter in outline:
            chapter_title = chapter.get("title", f"Chapter {chapter.get('chapter_id')}")
            logger.info(f"\n{'='*50}\n開始推演章節: {chapter_title}\n{'='*50}")
            
            author_intent = AuthorIntent(**chapter.get("author_intent", {}))
            chaos_level = chapter.get("chaos_level", 0.5)
            base_context = chapter.get("base_context", "")
            
            # 階段 1 & 2: 初稿生成與自動迭代
            scene_id = None
            last_draft = ""
            
            try:
                async for event in self.drafting.generate_initial_draft_stream(
                    self.project_id, base_context, author_intent, char_list, chaos_level
                ):
                    if event.get("step") == "init":
                        scene_id = event.get("scene_id")
                    elif event.get("step") == "critique_completed":
                        # 初稿完成，獲取內容
                        with SessionLocal() as db:
                            from ..models.database import IterationTraceDB
                            trace = db.query(IterationTraceDB).filter_by(scene_id=scene_id, iteration_round=1).first()
                            if trace:
                                last_draft = trace.draft_content
                
                # 自動定稿 (目前批處理默認使用初稿評分後的結果，不執行複雜的人類交互)
                if scene_id:
                    final_story_chapters.append(f"## {chapter_title}\n\n{last_draft}\n")
                    
                    # 階段 4: 導演提案
                    world_rules = self.global_world_rules
                    draft_summary = last_draft[:500] if last_draft else "(本章未生成草稿)"
                    pitch = await self.director.pitch_next_scene(
                        world_rules, char_list, self.world_states, self.world_clocks, [], draft_summary
                    )
                    final_pitches.append(pitch)
                    logger.info(f"導演提案: {pitch.get('pitch_title')}")
            
            except Exception as e:
                logger.error(f"章節 {chapter_title} 推演失敗: {traceback.format_exc()}")
                continue

            await asyncio.sleep(1)
            
        return {
            "story": "\n\n".join(final_story_chapters),
            "final_character_states": self.character_states,
            "director_pitches": final_pitches
        }

    def _update_relationships(self, changes):
        for ch in changes:
            key = f"{ch['source']}->{ch['target']}"
            if key not in self.relationships: self.relationships[key] = {"trust": 50, "fear": 0, "affection": 0}
            r = self.relationships[key]
            r["trust"] = max(0, min(100, r["trust"] + ch.get("trust_change", 0)))
            r["fear"] = max(0, min(100, r["fear"] + ch.get("fear_change", 0)))
            r["affection"] = max(0, min(100, r["affection"] + ch.get("affection_change", 0)))
            logger.info(f"关系演化 [{key}]: 信任{ch.get('trust_change',0)}, 恐惧{ch.get('fear_change',0)} ({ch.get('reason','')})")
