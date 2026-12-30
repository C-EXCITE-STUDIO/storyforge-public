import json
import asyncio
from typing import List, Dict, Any, Tuple
from ..utils.logger import get_logger
from .agents.mutation import MutationAgent
from ..repositories.character_repository import CharacterRepository
from ..repositories.project_repository import ProjectRepository

logger = get_logger('storyforge.services.evolution_service')

class EvolutionService:
    """處理模擬後的角色演化、世界狀態變遷與關係矩陣更新"""
    def __init__(self, 
                 character_repo: CharacterRepository,
                 project_repo: ProjectRepository,
                 mutation_agent: MutationAgent):
        self.char_repo = character_repo
        self.proj_repo = project_repo
        self.mutation_agent = mutation_agent

    async def apply_round_mutations(self, 
                                   project_id: str,
                                   narrative: str, 
                                   profiles: List[dict], mutation_results=None) -> Dict[str, Any]:
        """結算單輪模擬後的演化效果"""
        
        # 1. 角色成長與狀態更新
        if mutation_results is None:
            mutation_results = await self.mutation_agent.apply_mutations(narrative, profiles)
        
        updated_profiles = []
        for char_mut in mutation_results.get("character_mutations", []):
            name = char_mut.get("name")
            # 更新數據庫中的角色檔案
            char_db = self.char_repo.get_by_name(project_id, name)
            if char_db:
                self.char_repo.update_profile(char_db.id, {
                    "status": char_mut.get("status"),
                    "current_motive": char_mut.get("motive")
                })
                # Linear scenes keep their state on the profile and the session.
                # A CharacterLifecycle row requires a real storyline foreign key.
            
            # 更新內存中的 profiles
            orig = next((p for p in profiles if p.get("name") == name), {})
            orig.update({
                "status": char_mut.get("status"),
                "current_motive": char_mut.get("motive")
            })
            updated_profiles.append(orig)

        # 2. 關係矩陣更新
        rel_changes = mutation_results.get("relationship_changes", [])
        for rel in rel_changes:
            self.char_repo.add_relationship(
                project_id, 
                rel.get("source"), rel.get("target"),
                rel.get("type", "UNKNOWN"), rel.get("strength", 0.5)
            )

        # 3. 世界狀態變遷 (資源、地理、法則)
        world_mutations = mutation_results.get("world_mutations", [])
        if world_mutations:
            # 實作世界狀態持久化：取出目前世界觀設定，將新法則或變異附加寫入
            proj_db = self.proj_repo.get_by_id(project_id)
            if proj_db:
                existing_rules = proj_db.global_world_rules or ""
                new_rules_text = "\n".join([f"- [{m.get('type', 'EVENT')}] {m.get('description', '')}: {m.get('impact', '')}" for m in world_mutations])
                self.proj_repo.update(project_id, global_world_rules=f"{existing_rules}\n\n[演化變動]\n{new_rules_text}")
                logger.info(f"成功持久化 {len(world_mutations)} 項世界變異 (Project: {project_id})")
        
        return {
            "updated_profiles": profiles,
            "character_mutations": mutation_results.get("character_mutations", []),
            "relationship_changes": rel_changes,
            "world_mutations": world_mutations
        }
