from flask import jsonify, request
from . import task_bp
from ..services.task_service import TaskService


@task_bp.route('', methods=['GET'])
def list_tasks():
    """
    列出所有異步任務
    """
    task_type = request.args.get('type')
    tasks = TaskService().list_tasks(task_type)
    return jsonify({"success": True, "data": tasks, "count": len(tasks)})


@task_bp.route('/<task_id>', methods=['GET'])
def get_task(task_id: str):
    """獲取特定任務狀態（也處理 llm-logs 特殊路由）"""
    if task_id == 'llm-logs':
        return _get_llm_logs()

    task_dict = TaskService().get_task(task_id)
    if not task_dict:
        return jsonify({"success": False, "error": f"任務不存在: {task_id}"}), 404
    return jsonify({"success": True, "data": task_dict})


def _get_llm_logs():
    """查詢 LLM 調用日誌"""
    from ..models.llm_call_log import LLMCallLogDB
    from ..models.database import SessionLocal

    project_id = request.args.get('project_id')
    limit = min(int(request.args.get('limit', 100)), 500)

    db = SessionLocal()
    try:
        q = db.query(LLMCallLogDB)
        if project_id:
            q = q.filter_by(project_id=project_id)
        logs = q.order_by(LLMCallLogDB.timestamp.desc()).limit(limit).all()
        return jsonify({
            "success": True,
            "data": [{
                "id": l.id,
                "timestamp": l.timestamp.isoformat() if l.timestamp else None,
                "feature": l.feature,
                "model": l.model,
                "model_tier": l.model_tier,
                "prompt_tokens": l.prompt_tokens,
                "completion_tokens": l.completion_tokens,
                "total_tokens": l.total_tokens,
                "latency_ms": l.latency_ms,
                "estimated_cost_usd": l.estimated_cost_usd,
                "session_id": l.session_id,
                "project_id": l.project_id,
                "success": l.success,
            } for l in logs],
            "count": len(logs),
        })
    finally:
        db.close()
