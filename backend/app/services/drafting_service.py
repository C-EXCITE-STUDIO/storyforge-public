import uuid
import asyncio
import json
from typing import AsyncGenerator, Dict, Any, List, Optional
from ..utils.logger import get_logger
from ..models.database import SessionLocal, SceneNodeDB, CharacterIntentDB, IterationTraceDB
from .agents.character import CharacterAgent
from .agents.world import WorldAgent
from .agents.narrative import NarrativeAgent
from .agents.mutation import MutationAgent
from .schemas.story_models import AuthorIntent

logger = get_logger('storyforge.services.drafting_service')

class DraftingService:
    """場景初稿生成與迭代優化的業務邏輯服務 (Drafting & Iteration)"""
    def __init__(self):
        self.world_agent = WorldAgent()
        self.narrative_agent = NarrativeAgent()
        self.mutation_agent = MutationAgent()

    async def generate_initial_draft_stream(self, 
                                          project_id: str,
                                          base_context: str, 
                                          author_intent: AuthorIntent, 
                                          characters: List[Dict],
                                          chaos_level: float = 0.5) -> AsyncGenerator[Dict[str, Any], None]:
        """
        初始化場景推演並流式生成初稿
        """
        scene_id = str(uuid.uuid4())
        yield {"step": "init", "scene_id": scene_id, "message": "正在創建場景節點..."}

        # 實例化角色代理
        char_agents = [CharacterAgent(c.get("name"), c.get("profile", {})) for c in characters]

        # Transaction 1: Create scene node
        with SessionLocal() as db:
            db.add(SceneNodeDB(
                id=scene_id,
                project_id=project_id,
                base_context=base_context,
                author_intent=author_intent.model_dump(),
                status="INIT"
            ))
            db.commit()

        yield {"step": "character_intent_start", "message": "正在並行獲取角色意圖..."}

        # 2. Parallel intent generation (no DB session held)
        tasks = [char.generate_intent(base_context) for char in char_agents]
        intent_objs = await asyncio.gather(*tasks)

        # Transaction 2: Write character intents
        with SessionLocal() as db:
            for intent in intent_objs:
                db.add(CharacterIntentDB(
                    scene_id=scene_id,
                    character_name=intent.character_name,
                    inner_monologue=intent.inner_monologue,
                    action_intent=intent.action_intent
                ))
                yield {
                    "step": "character_intent",
                    "character_name": intent.character_name,
                    "inner_monologue": intent.inner_monologue,
                    "action_intent": intent.action_intent
                }
            db.commit()

        # 3. World resolution (no DB session held during LLM call)
        yield {"step": "world_resolution_start", "message": "正在結算世界變數..."}
        resolution = await self.world_agent.resolve_intents(base_context, intent_objs, chaos_level)

        # Transaction 3: Update scene with resolution
        with SessionLocal() as db:
            db.query(SceneNodeDB).filter_by(id=scene_id).update({
                "resolution_result": resolution,
                "status": "RESOLVED"
            })
            db.commit()
        yield {"step": "world_resolution", "resolution_result": resolution}

        # 4. Stream narrative (no DB session held during LLM call)
        yield {"step": "draft_start", "message": "正在流式生成初稿..."}
        full_draft = ""
        async for chunk in self.narrative_agent.draft_stream(
            author_intent.model_dump(), base_context, resolution, intent_objs
        ):
            full_draft += chunk
            yield {"step": "draft_chunk", "chunk": chunk}

        # 5. Self-critique (no DB session held during LLM call)
        yield {"step": "critique_start", "message": "正在執行自動校正..."}
        critique, score = await self.narrative_agent.critique(full_draft, author_intent.model_dump())

        # Transaction 4: Write iteration trace and update status
        with SessionLocal() as db:
            db.add(IterationTraceDB(
                scene_id=scene_id,
                iteration_round=1,
                draft_content=full_draft,
                self_critique=critique,
                alignment_score=score
            ))
            db.query(SceneNodeDB).filter_by(id=scene_id).update({"status": "WAITING_FOR_REVIEW"})
            db.commit()

            yield {
                "step": "critique_completed",
                "iteration": 1,
                "score": score,
                "critique": critique,
                "scene_id": scene_id
            }

    async def run_iteration_stream(self, 
                                  scene_id: str, 
                                  human_feedback: str = "", 
                                  force_complete: bool = False) -> AsyncGenerator[Dict[str, Any], None]:
        """
        基於反饋執行單輪迭代優化
        """
        with SessionLocal() as db:
            scene_db = db.query(SceneNodeDB).filter_by(id=scene_id).first()
            if not scene_db:
                yield {"step": "error", "message": f"場景 {scene_id} 不存在"}
                return

            if force_complete:
                last_trace = db.query(IterationTraceDB).filter_by(scene_id=scene_id).order_by(IterationTraceDB.iteration_round.desc()).first()
                if last_trace is None:
                    yield {"step": "error", "message": f"場景 {scene_id} 沒有可用的迭代記錄"}
                    return
                scene_db.final_content = last_trace.draft_content
                scene_db.status = "COMPLETED"
                db.commit()
                yield {"step": "complete", "final_content": scene_db.final_content}
                return
                
            last_trace = db.query(IterationTraceDB).filter_by(scene_id=scene_id).order_by(IterationTraceDB.iteration_round.desc()).first()
            current_round = (last_trace.iteration_round if last_trace else 0) + 1
            if last_trace is None:
                yield {"step":"error","message":"尚未完成初稿"}
                return
            combined_feedback = f"AI主編：{last_trace.self_critique}\n" + (f"人類：{human_feedback}" if human_feedback else "")
            
            intents = db.query(CharacterIntentDB).filter_by(scene_id=scene_id).all()
            
            yield {"step": "draft_start", "message": "正在流式生成修訂稿..."}
            full_draft = ""
            async for chunk in self.narrative_agent.draft_stream(
                scene_db.author_intent, scene_db.base_context, scene_db.resolution_result, 
                intents, last_trace.draft_content if last_trace else "", combined_feedback
            ):
                full_draft += chunk
                yield {"step": "draft_chunk", "chunk": chunk}
            
            critique, score = await self.narrative_agent.critique(full_draft, scene_db.author_intent)
            
            db.add(IterationTraceDB(
                scene_id=scene_id, 
                iteration_round=current_round, 
                draft_content=full_draft, 
                self_critique=critique, 
                alignment_score=score
            ))
            
            # 自動定稿閾值
            if score >= 9 and not human_feedback:
                scene_db.final_content = full_draft
                scene_db.status = "COMPLETED"
                db.commit()
                yield {"step": "complete", "final_content": full_draft}
            else:
                scene_db.status = "WAITING_FOR_REVIEW"
                db.commit()
                yield {
                    "step": "critique_completed", 
                    "iteration": current_round, 
                    "score": score, 
                    "critique": critique
                }
