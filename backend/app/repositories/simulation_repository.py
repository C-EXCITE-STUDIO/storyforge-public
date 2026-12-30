import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from ..models.database import (
    SimulationSessionDB, SimulationRoundDB, ForeshadowingDB,
    SceneNodeDB, CharacterIntentDB, IterationTraceDB,
    CausalNodeDB, CausalEdgeDB, StorylineDB, StorylineRoundDB
)

class SimulationRepository:
    def __init__(self, db: Session):
        self.db = db

    # --- Sessions ---
    def get_session(self, session_id: str) -> Optional[SimulationSessionDB]:
        return self.db.query(SimulationSessionDB).filter_by(id=session_id).first()

    def get_project_sessions(self, project_id: str) -> List[SimulationSessionDB]:
        return self.db.query(SimulationSessionDB).filter_by(project_id=project_id).order_by(SimulationSessionDB.created_at.desc()).all()

    def create_session(self, project_id: str, config: dict) -> SimulationSessionDB:
        session = SimulationSessionDB(
            id=f"sim_{uuid.uuid4().hex[:8]}",
            project_id=project_id,
            profiles=json.dumps(config.get("profiles", []), ensure_ascii=False),
            world_context=config.get("world_context", ""),
            story_premise=config.get("story_premise", ""),
            total_rounds=config.get("total_rounds", 5),
            narrative_style=config.get("narrative_style", {}),
            status="RUNNING"
        )
        self.db.add(session)
        self.db.commit()
        return session

    # --- Rounds ---
    def get_round(self, session_id: str, round_num: int) -> Optional[SimulationRoundDB]:
        return self.db.query(SimulationRoundDB).filter_by(session_id=session_id, round_num=round_num).first()

    def get_all_rounds(self, session_id: str) -> List[SimulationRoundDB]:
        return self.db.query(SimulationRoundDB).filter_by(session_id=session_id).order_by(SimulationRoundDB.round_num).all()

    def add_round(self, session_id: str, round_data: dict) -> SimulationRoundDB:
        rnd = SimulationRoundDB(
            id=f"rnd_{uuid.uuid4().hex[:8]}",
            session_id=session_id,
            round_num=round_data.get("round_num"),
            scene_config=json.dumps(round_data.get("scene_config", {}), ensure_ascii=False),
            actions=json.dumps(round_data.get("actions", []), ensure_ascii=False),
            narrative_summary=round_data.get("narrative", ""),
            key_developments=json.dumps(round_data.get("key_developments", []), ensure_ascii=False),
            tension_change=round_data.get("tension_change", 0.0)
        )
        self.db.add(rnd)
        self.db.commit()
        return rnd

    # --- Foreshadowing ---
    def get_foreshadowings(self, session_id: str) -> List[ForeshadowingDB]:
        return self.db.query(ForeshadowingDB).filter_by(session_id=session_id).all()

    def add_foreshadowing(self, session_id: str, description: str, trigger_condition: str):
        fs = ForeshadowingDB(
            id=f"fs_{uuid.uuid4().hex[:8]}",
            session_id=session_id,
            description=description,
            trigger_condition=trigger_condition
        )
        self.db.add(fs)
        self.db.commit()

    # --- Scene Nodes (Interactive Mode) ---
    def get_scene_node(self, node_id: str) -> Optional[SceneNodeDB]:
        return self.db.query(SceneNodeDB).filter_by(id=node_id).first()

    def create_scene_node(self, scene_id: str, data: dict) -> SceneNodeDB:
        node = SceneNodeDB(
            id=scene_id,
            project_id=data.get("project_id"),
            final_content=data.get("base_context"),
            base_context=data.get("base_context"),
            author_intent=data.get("author_intent", {}),
            status="COMPLETED"
        )
        self.db.add(node)
        self.db.commit()
        return node

    # --- Storylines (Multi-Timeline & What-If) ---
    def get_storyline(self, storyline_id: str) -> Optional[StorylineDB]:
        return self.db.query(StorylineDB).filter_by(id=storyline_id).first()

    def create_storyline(self, session_id: str, title: str, parent_round_index: int = 0) -> StorylineDB:
        sl = StorylineDB(
            id=f"sl_{uuid.uuid4().hex[:8]}",
            session_id=session_id,
            title=title,
            current_round_index=parent_round_index,
            status="ACTIVE"
        )
        self.db.add(sl)
        self.db.commit()
        return sl

    def add_storyline_round(self, storyline_id: str, round_data: dict) -> StorylineRoundDB:
        rnd = StorylineRoundDB(
            id=f"slr_{uuid.uuid4().hex[:8]}",
            storyline_id=storyline_id,
            round_num=round_data.get("round_num"),
            scene_config=json.dumps(round_data.get("scene_config", {}), ensure_ascii=False),
            actions=json.dumps(round_data.get("actions", []), ensure_ascii=False),
            narrative_summary=round_data.get("narrative", ""),
            key_developments=json.dumps(round_data.get("key_developments", []), ensure_ascii=False)
        )
        self.db.add(rnd)
        self.db.commit()
        return rnd
