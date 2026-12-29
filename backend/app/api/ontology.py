from flask import request, jsonify
from . import ontology_bp
from ..utils.logger import get_logger
from ..models.database import SessionLocal
from ..repositories.project_repository import ProjectRepository
from ..services.ontology_service import OntologyService
import asyncio

logger = get_logger('storyforge.api.ontology')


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


@ontology_bp.route('/generate', methods=['POST'])
def generate_ontology():
    """
    上傳文件，分析生成本體定義
    """
    try:
        simulation_requirement = request.form.get('simulation_requirement', '')
        project_name = request.form.get('project_name', 'Unnamed Project')
        additional_context = request.form.get('additional_context', '')

        if not simulation_requirement:
            return jsonify({
                "success": False,
                "error": "請提供模擬需求描述 (simulation_requirement)"
            }), 400

        uploaded_files = request.files.getlist('files')
        if not uploaded_files or all(not f.filename for f in uploaded_files):
            return jsonify({
                "success": False,
                "error": "請至少上傳一個文檔文件"
            }), 400

        with SessionLocal() as db:
            project_repo = ProjectRepository(db)
            service = OntologyService(project_repo)

            result = _run_await(service.process_upload_and_generate(
                project_name,
                simulation_requirement,
                uploaded_files,
                additional_context
            ))

            return jsonify({
                "success": True,
                "data": result
            })

    except Exception as e:
        logger.error(f"生成本體失敗: {e}", exc_info=True)
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
