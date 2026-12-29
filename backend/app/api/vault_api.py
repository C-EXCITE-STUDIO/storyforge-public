import os
import uuid
import threading
from flask import request, jsonify
from . import vault_bp
from ..utils.logger import get_logger
from ..models.database import SessionLocal
from ..repositories.project_repository import ProjectRepository
from ..services.vault_service import VaultService
from ..services.novel_graph import NovelGraph
from ..models.database import GraphNodeDB, GraphEdgeDB

logger = get_logger('storyforge.api.vault')

def get_vault_service(db):
    project_repo = ProjectRepository(db)
    return VaultService(project_repo)

@vault_bp.route('/link', methods=['POST'])
def vault_link():
    try:
        data = request.get_json()
        project_id = data.get('project_id')
        vault_path = data.get('vault_path')

        if not project_id or not vault_path:
            return jsonify({"success": False, "error": "缺少 project_id 或 vault_path"}), 400

        with SessionLocal() as db:
            service = get_vault_service(db)
            result = service.link_vault(project_id, vault_path)
            
            return jsonify({
                "success": True,
                "data": result
            })

    except Exception as e:
        logger.error(f"Vault 連結失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@vault_bp.route('/scan', methods=['POST'])
def vault_scan():
    try:
        data = request.get_json()
        project_id = data.get('project_id')

        if not project_id:
            return jsonify({"success": False, "error": "缺少 project_id"}), 400

        with SessionLocal() as db:
            service = get_vault_service(db)
            task_id = service.start_scan_task(project_id)
            
            return jsonify({
                "success": True, 
                "data": {
                    "project_id": project_id, 
                    "task_id": task_id, 
                    "message": "掃描任務已啟動"
                }
            })

    except Exception as e:
        logger.error(f"Vault 掃描啟動失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@vault_bp.route('/status/<project_id>', methods=['GET'])
def vault_status(project_id: str):
    try:
        with SessionLocal() as db:
            service = get_vault_service(db)
            status = service.get_scan_status(project_id)
            return jsonify({"success": True, "data": status})
    except Exception as e:
        logger.error(f"獲取 Vault 狀態失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@vault_bp.route('/files/<project_id>', methods=['GET'])
def vault_files(project_id: str):
    try:
        with SessionLocal() as db:
            service = get_vault_service(db)
            files = service.list_files(project_id)
            return jsonify({"success": True, "data": files, "count": len(files)})
    except Exception as e:
        logger.error(f"列出 Vault 文件失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@vault_bp.route('/ontology/generate', methods=['POST'])
def vault_ontology_generate():
    try:
        data = request.get_json()
        project_id = data.get('project_id')

        if not project_id:
            return jsonify({"success": False, "error": "缺少 project_id"}), 400

        with SessionLocal() as db:
            service = get_vault_service(db)
            task_id = service.start_ontology_task(project_id)
            
            return jsonify({
                "success": True, 
                "data": {
                    "project_id": project_id, 
                    "task_id": task_id, 
                    "message": "本體生成任務已啟動"
                }
            })

    except Exception as e:
        logger.error(f"Vault 本體生成啟動失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@vault_bp.route('/context', methods=['POST'])
def vault_context():
    """根據當前文件路徑，聚合相關圖譜上下文。"""
    try:
        data = request.get_json()
        project_id = data.get('project_id')
        file_path = data.get('file_path', '')

        if not project_id:
            return jsonify({"success": False, "error": "缺少 project_id"}), 400

        with SessionLocal() as db:
            ng = NovelGraph()

            # 1. 從文件路徑推斷類型（如 01_Character/xxx.md → character）
            path_lower = file_path.lower().replace('\\', '/')
            inferred_type = None
            type_map = {
                '01_character': 'character', '02_location': 'location',
                '03_faction': 'faction', '04_event': 'event',
                '05_worldlaw': 'world_law', '06_storyprop': 'story_prop',
                '07_relationship': 'relationship', '08_chapter': 'chapter',
            }
            for prefix, etype in type_map.items():
                if prefix in path_lower:
                    inferred_type = etype
                    break

            # 2. 從文件名推斷可能的實體名稱
            filename = os.path.splitext(os.path.basename(file_path))[0] if file_path else ''

            # 3. 查詢相關圖譜節點
            related_entities = []

            # 按名稱精確匹配
            if filename:
                exact = ng.find_node_by_name(db, project_id, filename)
                if exact:
                    related_entities.append({
                        "id": exact.id, "name": exact.name, "type": exact.type,
                        "description": (exact.description or "")[:200],
                        "match": "exact",
                    })

            # 按類型查詢同類實體（最多 10 個）
            if inferred_type:
                type_nodes = db.query(GraphNodeDB).filter_by(
                    project_id=project_id, type=inferred_type, is_deleted=False,
                ).order_by(GraphNodeDB.created_at.desc()).limit(10).all()
                for n in type_nodes:
                    if n.name != filename:
                        related_entities.append({
                            "id": n.id, "name": n.name, "type": n.type,
                            "description": (n.description or "")[:200],
                            "match": "type",
                        })

            # 4. 如果找到精確匹配，查詢其相關邊（連接的實體）
            connected = []
            exact_id = next((e["id"] for e in related_entities if e["match"] == "exact"), None)
            if exact_id:
                edges = db.query(GraphEdgeDB).filter(
                    GraphEdgeDB.project_id == project_id,
                    GraphEdgeDB.is_deleted == False,
                    ((GraphEdgeDB.source_node_id == exact_id) | (GraphEdgeDB.target_node_id == exact_id)),
                ).limit(20).all()
                seen = {exact_id}
                for e in edges:
                    other_id = e.target_node_id if e.source_node_id == exact_id else e.source_node_id
                    if other_id in seen:
                        continue
                    seen.add(other_id)
                    other = ng.get_node(db, other_id)
                    if other:
                        connected.append({
                            "id": other.id, "name": other.name, "type": other.type,
                            "relationship": e.relationship_type,
                            "description": (other.description or "")[:200],
                        })

            # 5. 世界法則（永遠相關）
            world_laws = db.query(GraphNodeDB).filter_by(
                project_id=project_id, type="world_law", is_deleted=False,
            ).limit(5).all()
            law_summaries = [
                {"name": l.name, "description": (l.description or "")[:150]}
                for l in world_laws
            ]

            return jsonify({
                "success": True,
                "data": {
                    "file_path": file_path,
                    "inferred_type": inferred_type,
                    "related_entities": related_entities[:15],
                    "connected_entities": connected[:10],
                    "world_laws": law_summaries,
                }
            })

    except Exception as e:
        logger.error(f"獲取 Vault 上下文失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500
