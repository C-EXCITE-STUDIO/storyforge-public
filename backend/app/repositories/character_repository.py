from datetime import datetime
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from ..models.database import CharacterProfileDB, CharacterRelationshipDB, CharacterLifecycleDB

class CharacterRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, character_id: str) -> Optional[CharacterProfileDB]:
        return self.db.query(CharacterProfileDB).filter_by(id=character_id).first()

    def get_by_project(self, project_id: str) -> List[CharacterProfileDB]:
        return self.db.query(CharacterProfileDB).filter_by(project_id=project_id).all()

    def get_by_name(self, project_id: str, name: str) -> Optional[CharacterProfileDB]:
        return self.db.query(CharacterProfileDB).filter_by(project_id=project_id, name=name).first()

    def create(self, project_id: str, profile_data: dict) -> CharacterProfileDB:
        import uuid
        char = CharacterProfileDB(
            id=f"char_{uuid.uuid4().hex[:8]}",
            project_id=project_id,
            name=profile_data.get("name", "Unknown"),
            identity=profile_data.get("identity", ""),
            beliefs=profile_data.get("beliefs", []),
            long_term_goal=profile_data.get("long_term_goal", ""),
            archetype=profile_data.get("archetype"),
            core_desire=profile_data.get("core_desire"),
            current_motive=profile_data.get("current_motive"),
            status=profile_data.get("status", "ACTIVE")
        )
        self.db.add(char)
        self.db.commit()
        return char

    def update_profile(self, character_id: str, updates: dict):
        char = self.get_by_id(character_id)
        if char:
            for k, v in updates.items():
                if hasattr(char, k):
                    setattr(char, k, v)
            char.updated_at = datetime.utcnow()
            self.db.commit()

    # --- Relationships ---
    def get_relationships(self, project_id: str) -> List[CharacterRelationshipDB]:
        return self.db.query(CharacterRelationshipDB).filter_by(project_id=project_id).all()

    def add_relationship(self, project_id: str, source: str, target: str, rel_type: str, strength: float = 0.5):
        import uuid
        # Check if already exists
        existing = self.db.query(CharacterRelationshipDB).filter_by(
            project_id=project_id, source_character_id=source, target_character_id=target).first()
        if existing:
            if rel_type:
                existing.relationship_type = rel_type
        else:
            rel = CharacterRelationshipDB(
                project_id=project_id,
                source_character_id=source,
                target_character_id=target,
                relationship_type=rel_type,
            )
            self.db.add(rel)
        self.db.flush()

    # --- Lifecycle ---
    def log_lifecycle(self, char_id: str, event_type: str, description: str, session_id: str = "", storyline_id: str = ""):
        import uuid
        # Get character name from id
        char = self.get_by_id(char_id)
        char_name = char.name if char else char_id
        log = CharacterLifecycleDB(
            id=f"life_{uuid.uuid4().hex[:8]}",
            session_id=session_id or "unknown",
            storyline_id="",
            character_name=char_name,
            status=event_type,
            current_motive=description[:500] if description else ""
        )
        self.db.add(log)
        self.db.flush()
