import traceback
import asyncio
from flask import request, jsonify
from . import character_bp
from ..utils.logger import get_logger
from ..models.database import SessionLocal
from ..repositories.character_repository import CharacterRepository
from ..services.character_service import CharacterService

logger = get_logger('storyforge.api.character')

def get_char_service(db):
    char_repo = CharacterRepository(db)
    return CharacterService(char_repo)

def _run_await(coro):
    """安全地在同步上下文中執行 async coroutine。"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
        else:
            return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)

@character_bp.route('/generate', methods=['POST'])
def generate_character_profiles():
    """
    為圖譜中的角色實體生成深度人設
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "請求體不能為空"}), 400

        graph_id = data.get('graph_id')
        project_id = data.get('project_id')
        world_context = data.get('world_context', '')

        if not graph_id:
            return jsonify({"success": False, "error": "graph_id 必填"}), 400

        with SessionLocal() as db:
            service = get_char_service(db)
            profiles = _run_await(service.generate_profiles_from_graph(
                graph_id=graph_id,
                project_id=project_id,
                world_context=world_context
            ))

            return jsonify({
                "success": True,
                "data": {
                    "profiles": profiles,
                    "total": len(profiles)
                }
            })

    except Exception as e:
        logger.error(f"角色人設生成失敗: {traceback.format_exc()}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@character_bp.route('/<graph_id>', methods=['GET'])
def get_character_profiles(graph_id: str):
    """
    獲取圖譜中已生成的角色人設
    """
    try:
        project_id = request.args.get('project_id', '')

        with SessionLocal() as db:
            service = get_char_service(db)
            profiles = service.get_profiles(graph_id, project_id=project_id)

            return jsonify({
                "success": True,
                "data": {
                    "profiles": profiles,
                    "total": len(profiles)
                }
            })

    except Exception as e:
        logger.error(f"獲取角色人設失敗: {traceback.format_exc()}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
