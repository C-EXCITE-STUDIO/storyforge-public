from datetime import datetime
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from ..models.database import StoryProjectDB, FactionDB, EventDB, WorldLawDB, LocationDB

class ProjectRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, project_id: str) -> Optional[StoryProjectDB]:
        return self.db.query(StoryProjectDB).filter_by(id=project_id).first()

    def get_all(self, limit: int = 100) -> List[StoryProjectDB]:
        return self.db.query(StoryProjectDB).order_by(StoryProjectDB.created_at.desc()).limit(limit).all()

    def create(self, name: str, description: str = "", requirement: str = "") -> StoryProjectDB:
        import uuid
        project = StoryProjectDB(
            id=f"proj_{uuid.uuid4().hex[:8]}",
            name=name,
            global_world_rules=requirement,
            mode="LOCAL"
        )
        self.db.add(project)
        self.db.commit()
        return project

    def update_status(self, project_id: str, status: str):
        project = self.get_by_id(project_id)
        if project:
            project.status = status
            project.updated_at = datetime.utcnow()
            self.db.commit()

    def update(self, project_id: str, **kwargs):
        """通用更新方法"""
        project = self.get_by_id(project_id)
        if project:
            for key, value in kwargs.items():
                if hasattr(project, key):
                    setattr(project, key, value)
            project.updated_at = datetime.utcnow()
            self.db.commit()
            return True
        return False

    # --- Factions & Events ---
    def get_factions(self, project_id: str) -> List[FactionDB]:
        return self.db.query(FactionDB).filter_by(project_id=project_id).all()

    def get_events(self, project_id: str) -> List[EventDB]:
        return self.db.query(EventDB).filter_by(project_id=project_id).all()

    def get_locations(self, project_id: str) -> List[LocationDB]:
        return self.db.query(LocationDB).filter_by(project_id=project_id).all()

    def get_laws(self, project_id: str) -> List[WorldLawDB]:
        return self.db.query(WorldLawDB).filter_by(project_id=project_id).all()

    def add_law(self, project_id: str, law_data: dict) -> WorldLawDB:
        import uuid
        law = WorldLawDB(
            id=f"law_{uuid.uuid4().hex[:8]}",
            project_id=project_id,
            law_name=law_data.get("law_name"),
            content=law_data.get("content"),
            category=law_data.get("category", "PHYSICS"),
            scope=law_data.get("scope", "WORLD"),
            status=law_data.get("status", "ACTIVE"),
            narrative_impact=law_data.get("narrative_impact", "")
        )
        self.db.add(law)
        self.db.commit()
        return law

    def reset_project(self, project_id: str, keep_characters: bool = True):
        """
        重置項目：刪除模擬數據、章節、圖譜節點等
        """
        from ..models.database import (
            SceneNodeDB, SimulationSessionDB, ChapterDB, 
            GraphNodeDB, GraphEdgeDB, GraphEventDB,
            ResearchNodeDB, ResearchEdgeDB, WorldStateDB,
            CharacterRelationshipDB, IterationTraceDB, CharacterIntentDB
        )

        # 1. 刪除模擬相關
        self.db.query(SimulationSessionDB).filter_by(project_id=project_id).delete()
        self.db.query(SceneNodeDB).filter_by(project_id=project_id).delete()
        
        # 2. 刪除故事內容與圖譜
        self.db.query(ChapterDB).filter_by(project_id=project_id).delete()
        self.db.query(GraphNodeDB).filter_by(project_id=project_id).delete()
        self.db.query(GraphEdgeDB).filter_by(project_id=project_id).delete()
        self.db.query(GraphEventDB).filter_by(project_id=project_id).delete()
        
        # 3. 刪除研究數據
        self.db.query(ResearchNodeDB).filter_by(project_id=project_id).delete()
        self.db.query(ResearchEdgeDB).filter_by(project_id=project_id).delete()
        
        # 4. 刪除動態世界狀態
        self.db.query(WorldStateDB).filter_by(project_id=project_id).delete()
        self.db.query(CharacterRelationshipDB).filter_by(project_id=project_id).delete()

        # 更新項目狀態
        project = self.get_by_id(project_id)
        if project:
            project.status = "ONTOLOGY_GENERATED" if keep_characters else "CREATED"
            project.updated_at = datetime.utcnow()
        
        self.db.commit()
        return True
