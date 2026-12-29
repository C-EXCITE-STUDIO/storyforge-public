"""
研究推演 API 路由

POST /api/research/analyze          — 觸發靈感孵化分析（異步）
GET  /api/research/task/<task_id>   — 輪詢任務狀態
GET  /api/research/nodes/<project_id> — 列出研究節點
GET  /api/research/node/<node_id>   — 取得節點詳情
GET  /api/research/edges/<project_id> — 列出研究邊
"""

import uuid
import asyncio
import traceback
import threading

from flask import request, jsonify
from . import research_bp

from ..models.task import TaskManager, TaskStatus
from ..models.database import SessionLocal
from ..services.research_engine import ResearchEngine
from ..utils.logger import get_logger

logger = get_logger('storyforge.api.research')

_task_manager = TaskManager()


# ────────── 分析（異步） ──────────

@research_bp.route('/analyze', methods=['POST'])
def analyze():
    """觸發靈感孵化分析（異步任務）"""
    try:
        data = request.get_json(force=True)
        project_id = data.get('project_id')
        file_paths = data.get('file_paths')

        if not project_id:
            return jsonify({"error": "MISSING_PARAM", "message": "缺少 project_id"}), 400

        if file_paths and len(file_paths) > 20:
            return jsonify({"error": "TOO_MANY_FILES", "message": "file_paths 最多 20 個"}), 400

        task_id = _task_manager.create_task("research_analyze")

        def run_analyze():
            try:
                _task_manager.update_task(
                    task_id, status=TaskStatus.PROCESSING,
                    message="靈感孵化分析中...", progress=10,
                )

                engine = ResearchEngine()
                with SessionLocal() as db:
                    result = asyncio.run(
                        engine.analyze(db, project_id, file_paths)
                    )
                    db.commit()

                _task_manager.complete_task(task_id, result)

            except Exception as e:
                logger.error(f"Research analyze task failed: {e}")
                _task_manager.fail_task(task_id, traceback.format_exc())

        thread = threading.Thread(target=run_analyze, daemon=True)
        thread.start()

        return jsonify({
            "success": True,
            "data": {
                "task_id": task_id,
                "message": "研究分析任務已啟動",
            },
        })

    except Exception as e:
        return jsonify({"error": "INTERNAL_ERROR", "message": str(e)}), 500


# ────────── 任務輪詢 ──────────

@research_bp.route('/task/<task_id>', methods=['GET'])
def get_task(task_id):
    """輪詢異步任務狀態"""
    task = _task_manager.get_task(task_id)
    if not task:
        return jsonify({"error": "NOT_FOUND", "message": f"任務 {task_id} 不存在"}), 404

    return jsonify({"success": True, "data": task.to_dict()})


# ────────── 節點查詢 ──────────

@research_bp.route('/nodes/<project_id>', methods=['GET'])
def list_nodes(project_id):
    """列出研究節點（分頁）"""
    try:
        page = request.args.get('page', 1, type=int)
        page_size = request.args.get('page_size', 50, type=int)
        status = request.args.get('status')
        node_type = request.args.get('node_type')

        engine = ResearchEngine()
        with SessionLocal() as db:
            result = engine.get_nodes(
                db, project_id,
                page=page, page_size=page_size,
                status=status, node_type=node_type,
            )

        return jsonify({"success": True, "data": result})

    except Exception as e:
        return jsonify({"error": "INTERNAL_ERROR", "message": str(e)}), 500


@research_bp.route('/node/<node_id>', methods=['GET'])
def get_node(node_id):
    """取得單一研究節點詳情"""
    try:
        engine = ResearchEngine()
        with SessionLocal() as db:
            result = engine.get_node(db, node_id)

        if not result:
            return jsonify({"error": "NOT_FOUND", "message": f"節點 {node_id} 不存在"}), 404

        return jsonify({"success": True, "data": result})

    except Exception as e:
        return jsonify({"error": "INTERNAL_ERROR", "message": str(e)}), 500


# ────────── 邊查詢 ──────────

@research_bp.route('/edges/<project_id>', methods=['GET'])
def list_edges(project_id):
    """列出研究邊"""
    try:
        node_id = request.args.get('node_id')

        engine = ResearchEngine()
        with SessionLocal() as db:
            edges = engine.get_edges(db, project_id, node_id=node_id)

        return jsonify({"success": True, "data": {"edges": edges}})

    except Exception as e:
        return jsonify({"error": "INTERNAL_ERROR", "message": str(e)}), 500
