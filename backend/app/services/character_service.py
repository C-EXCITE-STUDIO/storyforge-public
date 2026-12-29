from typing import List, Dict, Any, Optional
from ..repositories.character_repository import CharacterRepository
from .character_profile_generator import CharacterProfileGenerator, CharacterProfile
from ..utils.logger import get_logger
from ..config import Config

logger = get_logger('storyforge.services.character_service')

class CharacterService:
    """角色人設生成與管理的業務邏輯服務"""
    def __init__(self, char_repo: CharacterRepository):
        self.char_repo = char_repo
        self.generator = CharacterProfileGenerator(
            api_key=Config.LLM_API_KEY,
            base_url=Config.LLM_BASE_URL,
            model_name=Config.LLM_MODEL_NAME
        )

    async def generate_profiles_from_graph(self, 
                                          graph_id: str, 
                                          project_id: str, 
                                          world_context: str = "") -> List[Dict[str, Any]]:
        """
        從圖譜生成角色深度人設並持久化
        """
        logger.info(f"為項目 {project_id} (圖譜 {graph_id}) 生成角色人設")
        
        # 調用生成器 (它內部會持久化到 DB)
        profiles = await self.generator.generate_profiles_for_graph(
            graph_id=graph_id,
            world_context=world_context,
            project_id=project_id
        )
        
        return [p.to_dict() for p in profiles]

    def get_profiles(self, graph_id: str, project_id: str) -> List[Dict[str, Any]]:
        """
        獲取已 cache 的角色人設
        """
        profiles = self.generator.get_cached_profiles(graph_id, project_id=project_id)
        return [p.to_dict() for p in profiles]

    def update_character_profile(self, character_id: str, updates: dict):
        """更新特定角色的人設"""
        self.char_repo.update_profile(character_id, updates)
