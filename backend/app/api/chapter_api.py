import json
import traceback
from flask import request, jsonify
from . import chapter_bp
from ..utils.logger import get_logger
from ..models.database import SessionLocal
from ..repositories.project_repository import ProjectRepository
from ..services.chapter_service import ChapterService

logger = get_logger('storyforge.api.chapter')

def get_chapter_service(db):
    project_repo = ProjectRepository(db)
    return ChapterService(db, project_repo)

@chapter_bp.route('/<project_id>/chapter', methods=['POST'])
def upload_chapter(project_id: str):
    """
    上傳章節並啟動分析
    """
    try:
        data = request.get_json() or {}
        chapter_text = data.get('chapter_text', '')
        chapter_num = data.get('chapter_num')

        if not chapter_text.strip():
            return jsonify({"success": False, "error": "章節文本不能為空"}), 400

        with SessionLocal() as db:
            service = get_chapter_service(db)
            result = service.upload_chapter(project_id, chapter_num, chapter_text)

            return jsonify({
                "success": True,
                "data": {
                    **result,
                    "message": "章節已上傳，正在處理中",
                },
            })

    except ValueError as ve:
        return jsonify({"success": False, "error": str(ve)}), 400
    except Exception as e:
        logger.error(f"上傳章節失敗: {traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500


@chapter_bp.route('/<project_id>/chapters', methods=['GET'])
def list_chapters(project_id: str):
    """
    獲取項目下的章節列表
    """
    try:
        with SessionLocal() as db:
            service = get_chapter_service(db)
            chapters = service.list_chapters(project_id)
            
            return jsonify({
                "success": True,
                "data": chapters,
                "count": len(chapters),
            })
    except Exception as e:
        logger.error(f"獲取章節列表失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@chapter_bp.route('/<project_id>/chapter/<int:chapter_num>', methods=['DELETE'])
def delete_chapter(project_id: str, chapter_num: int):
    """
    軟刪除章節
    """
    try:
        with SessionLocal() as db:
            service = get_chapter_service(db)
            success = service.delete_chapter(project_id, chapter_num)
            
            if not success:
                return jsonify({"success": False, "error": f"章節 {chapter_num} 不存在"}), 404
                
        return jsonify({"success": True, "message": f"章節 {chapter_num} 已刪除"})
    except Exception as e:
        logger.error(f"刪除章節失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@chapter_bp.route('/<project_id>/graph/diff', methods=['GET'])
def graph_diff(project_id: str):
    """
    獲取兩個章節間的圖譜差異
    """
    try:
        from_ch = request.args.get('from', type=int)
        to_ch = request.args.get('to', type=int)

        if from_ch is None or to_ch is None:
            return jsonify({"success": False, "error": "需要 from 和 to 參數"}), 400

        with SessionLocal() as db:
            service = get_chapter_service(db)
            diff = service.get_graph_diff(project_id, from_ch, to_ch)

        return jsonify({"success": True, "data": diff})
    except Exception as e:
        logger.error(f"獲取圖譜差異失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500
