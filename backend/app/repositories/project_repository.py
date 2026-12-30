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

    def clear_workspace(self, project_id, *, deleting=False, keep_characters=True):
        """Purge owned child rows before their parents, never touching external notes."""
        from sqlalchemy import delete, select
        from ..models.database import Base
        tables = Base.metadata.tables
        sessions = select(tables["simulation_sessions"].c.id).where(
            tables["simulation_sessions"].c.project_id == project_id)
        scenes = select(tables["scene_nodes"].c.id).where(
            tables["scene_nodes"].c.project_id == project_id)
        lines = select(tables["storylines"].c.id).where(
            tables["storylines"].c.session_id.in_(sessions))
        preserve = {"story_projects", "project_hints", "vault_files", "research_nodes",
                    "research_edges", "motifs", "emotion_nodes", "world_laws", "locations",
                    "factions", "events", "story_props"}
        if keep_characters:
            preserve.add("character_profiles")
        for table in reversed(Base.metadata.sorted_tables):
            if table.name == "story_projects" or (not deleting and table.name in preserve):
                continue
            cols = table.c
            if "project_id" in cols:
                match = cols.project_id == project_id
            elif "session_id" in cols:
                match = cols.session_id.in_(sessions)
            elif "scene_id" in cols:
                match = cols.scene_id.in_(scenes)
            elif "storyline_id" in cols:
                match = cols.storyline_id.in_(lines)
            else:
                continue
            self.db.execute(delete(table).where(match))
        if deleting:
            self.db.execute(delete(StoryProjectDB).where(StoryProjectDB.id == project_id))
