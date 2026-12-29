import os
import uuid
import threading
from flask import request, jsonify
from . import vault_bp
from ..utils.logger import get_logger
from ..models.database import SessionLocal
from ..repositories.project_repository import ProjectRepository
from ..services.vault_service import VaultService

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
