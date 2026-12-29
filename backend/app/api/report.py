"""
報告與審計相關 API 路由
"""

import traceback
from flask import request, jsonify
from . import report_bp
from ..config import Config
from ..utils.logger import get_logger
from ..models.task import TaskManager, TaskStatus
from ..services.narrative_agent import NarrativeAnalyzer

logger = get_logger('storyforge.api.report')

@report_bp.route('/generate', methods=['POST'])
def generate_report():
    """
    觸發故事審計報告生成（異步）
    """
    try:
        data = request.get_json()
        graph_id = data.get('graph_id')
        project_id = data.get('project_id', '')
        world_context = data.get('world_context', '')

        if not graph_id:
            return jsonify({"success": False, "error": "graph_id 必填"}), 400

        task_id = TaskManager().create_task("report_generation")
        
        def run_analysis():
            try:
                TaskManager().update_task(task_id, status=TaskStatus.RUNNING, message="正在分析故事邏輯...", progress=20)
                
                analyzer = NarrativeAnalyzer(
                    api_key=Config.LLM_API_KEY,
                    base_url=Config.LLM_BASE_URL,
                    model_name=Config.LLM_MODEL_NAME,
                )
                
                result = analyzer.analyze(
                    graph_id=graph_id,
                    world_context=world_context,
                    project_id=project_id or None,
                )
                
                TaskManager().update_task(
                    task_id, 
                    status=TaskStatus.COMPLETED, 
                    message="分析完成", 
                    progress=100,
                    result=result.to_dict()
                )
            except Exception as e:
                logger.error(f"異步報告生成失敗: {traceback.format_exc()}")
                TaskManager().update_task(task_id, status=TaskStatus.FAILED, error=str(e))

        import threading
        thread = threading.Thread(target=run_analysis, daemon=True)
        thread.start()

        return jsonify({
            "success": True,
            "data": {
                "task_id": task_id,
                "message": "分析任務已啟動"
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@report_bp.route('/generate/status', methods=['GET'])
def get_report_status():
    """
    查詢報告生成任務狀態
    """
    task_id = request.args.get('task_id')
    if not task_id:
        return jsonify({"success": False, "error": "task_id 必填"}), 400
        
    task = TaskManager().get_task(task_id)
    if not task:
        return jsonify({"success": False, "error": "任務不存在"}), 404
        
    return jsonify({
        "success": True,
        "data": task.to_dict()
    })

@report_bp.route('/<report_id>', methods=['GET'])
def get_report(report_id):
    """
    獲取指定報告詳情（此處簡化為從任務結果中獲取）
    """
    task = TaskManager().get_task(report_id)
    if not task or task.status != TaskStatus.COMPLETED:
        return jsonify({"success": False, "error": "未找到已完成的報告"}), 404
        
    return jsonify({
        "success": True,
        "data": task.result
    })

@report_bp.route('/<report_id>/agent-log', methods=['GET'])
def get_agent_log(report_id):
    """
    獲取 Agent 運行日誌（對接 TaskManager 的 message/progress）
    """
    task = TaskManager().get_task(report_id)
    if not task:
        return jsonify({"success": False, "error": "任務不存在"}), 404

    # 此處返回模擬日誌，實際可從更詳細的日誌記錄器獲取
    return jsonify({
        "success": True,
        "data": {
            "logs": [
                f"[INFO] 任務狀態: {task.status}",
                f"[INFO] 當前消息: {task.message}",
                f"[INFO] 進度: {task.progress}%"
            ]
        }
    })

@report_bp.route('/chat', methods=['POST'])
def chat_with_report():
    """
    與敘事審計師對話（對接 LLM）
    """
    try:
        data = request.get_json()
        message = data.get('message')
        context = data.get('context', {}) # 包含當前審計結果

        if not message:
            return jsonify({"success": False, "error": "message 必填"}), 400

        # 此處應調用真正的 LLM，目前返回模擬響應
        # 後續可接入專門的 Auditor Chat Agent
        response_text = f"對於您提到的「{message}」，我建議您關注故事中角色動機的連續性。目前的分析顯示這裡可能存在邏輯斷點。"

        return jsonify({
            "success": True,
            "data": {
                "reply": response_text
            }
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
