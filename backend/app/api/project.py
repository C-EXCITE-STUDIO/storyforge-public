from flask import request, jsonify
import json
from . import project_bp
from ..models.project import ProjectManager, ProjectStatus
from ..models.task import TaskManager
from ..models.database import SessionLocal
from ..repositories.project_repository import ProjectRepository
from ..repositories.character_repository import CharacterRepository
from ..repositories.simulation_repository import SimulationRepository
from ..utils.logger import get_logger
from ..config import Config

logger = get_logger('storyforge.api.project')

@project_bp.route('/<project_id>', methods=['GET'])
def get_project(project_id: str):
    """
    獲取項目詳情（ProjectManager 文件系統為權威數據源，DB 聚合補充）
    """
    # 主要數據從文件系統讀取
    project = ProjectManager.get_project(project_id)
    if not project:
        return jsonify({"success": False, "error": f"項目不存在: {project_id}"}), 404

    # 嘗試從 DB 聚合補充數據
    try:
        with SessionLocal() as db:
            # 節點/邊計數
            from ..models.database import GraphNodeDB, GraphEdgeDB
            node_count = db.query(GraphNodeDB).filter_by(project_id=project_id, is_deleted=False).count()
            edge_count = db.query(GraphEdgeDB).filter_by(project_id=project_id, is_deleted=False).count()
            project.nodes = node_count
            project.edges = edge_count
            project.chars = len(project.profiles) if project.profiles else 0

            char_repo = CharacterRepository(db)
            sim_repo = SimulationRepository(db)

            # 1. 獲取角色
            characters = char_repo.get_by_project(project_id)
            if characters:
                project.profiles = [c.to_dict() if hasattr(c, 'to_dict') else
                                    {"name": c.name, "identity": c.identity, "status": c.status} for c in characters]

            # 2. 獲取最近一次模擬時間線
            from ..models.database import SimulationSessionDB, SimulationRoundDB
            session = (db.query(SimulationSessionDB)
                       .filter_by(project_id=project_id)
                       .filter(SimulationSessionDB.id.in_(db.query(SimulationRoundDB.session_id)))
                       .order_by(SimulationSessionDB.updated_at.desc()).first())

            if session:
                project.timeline = [
                    {"_id": r.id, "round": r.round_num, "content": r.narrative_summary,
                     "session_id": session.id, "action_type": "ACT",
                     "key_developments": json.loads(r.key_developments or "[]"),
                     "storyline_id": json.loads(r.scene_config or "{}").get("storyline_id")}
                    for r in sim_repo.get_all_rounds(session.id)
                ]

            # 3. 獲取版本歷史
            from ..models.database import CausalNodeDB, CausalEdgeDB
            sessions = sim_repo.get_project_sessions(project_id)
            project.versions = []

            for i, s in enumerate(sessions):
                node_count = db.query(CausalNodeDB).filter_by(session_id=s.id).count()
                edge_count = db.query(CausalEdgeDB).filter_by(session_id=s.id).count()

                project.versions.append({
                    "version": len(sessions) - i,
                    "id": s.id,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                    "status": s.status,
                    "message": f"模擬推演: {json.loads(s.scenario_config or '{}').get('story_premise', '未命名')[:30]}...",
                    "rounds": s.current_round_index,
                    "nodes": node_count,
                    "edges": edge_count,
                    "characters": len(characters) if characters else 0,
                    "tags": ["Auto-Save"] if i == 0 else []
                })

            # 4. 獲取審計報告
            tasks = TaskManager().list_tasks()
            completed_reports = [t for t in tasks if t.get('task_type') == 'report_generation' and t.get('status') == 'completed' and (t.get('result') or {}).get('project_id') == project_id]
            if completed_reports:
                project.audit_report = completed_reports[0].get('result')

    except Exception as e:
        logger.warning(f"聚合項目數據時發生非致命錯誤: {e}")

    return jsonify({
        "success": True,
        "data": project.to_dict()
    })


@project_bp.route('/list', methods=['GET'])
def list_projects():
    """列出所有项目（从文件系统读取，ProjectManager 为权威数据源）"""
    limit = request.args.get('limit', 50, type=int)
    projects = ProjectManager.list_projects(limit=limit)
    return jsonify({
        "success": True,
        "data": [p.to_dict() for p in projects],
        "count": len(projects)
    })


@project_bp.route('/<project_id>', methods=['DELETE'])
def delete_project(project_id: str):
    """删除项目"""
    return _change_project(project_id, deleting=True)


def _change_project(project_id, deleting=False, keep_characters=True):
    import shutil
    import uuid
    from pathlib import Path
    from ..models.database import ChapterDB
    try:
        project = ProjectManager.get_project(project_id)
    except ValueError:
        project = None
    if not project or not project_id.startswith("proj_"):
        return jsonify(success=False, error="找不到專案"), 404
    folder = Path(ProjectManager._get_project_dir(project_id))
    saved = folder / "project.json"
    backup = folder.with_name(".pending-" + uuid.uuid4().hex)
    original = saved.read_bytes()
    with SessionLocal() as db:
        if (project.status == ProjectStatus.GRAPH_BUILDING or db.query(ChapterDB).filter(
                ChapterDB.project_id == project_id,
                ChapterDB.status.in_(["uploaded","extracting","ner_done"])).first()):
            return jsonify(success=False, error="請等待背景工作結束"), 409
        try:
            repo = ProjectRepository(db)
            repo.clear_workspace(project_id, deleting=deleting, keep_characters=keep_characters)
            if deleting:
                folder.rename(backup)
            else:
                project.graph_id = project.graph_build_task_id = project.error = None
                project.nodes = project.edges = 0
                project.versions, project.timeline, project.audit_report = [], [], None
                if not keep_characters:
                    project.profiles, project.chars = [], 0
                project.status = ProjectStatus.ONTOLOGY_GENERATED if project.ontology else ProjectStatus.CREATED
                row = repo.get_by_id(project_id)
                if row:
                    row.status = project.status.value
                ProjectManager.save_project(project)
            db.commit()
        except Exception:
            db.rollback()
            if backup.exists():
                backup.rename(folder)
            elif not deleting:
                saved.write_bytes(original)
            raise
    if deleting:
        shutil.rmtree(backup)
    return jsonify(success=True, data={"project_id":project_id}, message="已刪除" if deleting else "已重置")


@project_bp.route('/factions/<project_id>', methods=['GET'])
def get_factions(project_id: str):
    """獲取項目下的所有勢力"""
    with SessionLocal() as db:
        repo = ProjectRepository(db)
        factions = repo.get_factions(project_id)
        result = []
        for f in factions:
            goals = f.goals
            if isinstance(goals, str):
                try: goals = json.loads(goals)
                except: goals = []
            result.append({
                "id": f.id, "name": f.name, "ideology": f.ideology, 
                "goals": goals or [], "allies": [], "enemies": []
            })
        return jsonify({"success": True, "data": result, "count": len(result)})


@project_bp.route('/events/<project_id>', methods=['GET'])
def get_events(project_id: str):
    """獲取項目下的所有事件"""
    with SessionLocal() as db:
        repo = ProjectRepository(db)
        events = repo.get_events(project_id)
        result = []
        for e in events:
            consequences = e.consequences
            if isinstance(consequences, str):
                try: consequences = json.loads(consequences)
                except: consequences = []
            result.append({
                "id": e.id, "title": e.title, "event_time": e.event_time,
                "description": e.description, "consequences": consequences or [],
                "world_line_id": e.world_line_id or "main", "causal_weight": e.causal_weight or 1
            })
    return jsonify({"success": True, "data": result, "count": len(result)})
@project_bp.route('/<project_id>/reset', methods=['POST'])
def reset_project(project_id: str):
    """
    重置項目：保留人設，清除推演進度
    """
    keep = (request.get_json(silent=True) or {}).get("keep_characters", True)
    if not isinstance(keep, bool):
        return jsonify(success=False, error="keep_characters 必須是布林值"), 400
    return _change_project(project_id, keep_characters=keep)
