from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ..models.database import ChapterDB
from ..services.chapter_manager import ChapterManager
from ..services.novel_graph import NovelGraph
from ..repositories.project_repository import ProjectRepository
from ..utils.logger import get_logger

logger = get_logger('storyforge.services.chapter_service')

class ChapterService:
    """章節管理與圖譜分析業務邏輯服務"""
    def __init__(self, db: Session, project_repo: ProjectRepository):
        self.db = db
        self.project_repo = project_repo
        self.manager = ChapterManager()
        self.graph = NovelGraph()

    def upload_chapter(self, project_id: str, chapter_num: Optional[int], chapter_text: str) -> Dict[str, Any]:
        """上傳新章節並啟動分析"""
        project = self.project_repo.get_by_id(project_id)
        if not project:
            raise ValueError(f"項目不存在: {project_id}")

        from ..models.project import ProjectManager
        metadata = ProjectManager.get_project(project_id)
        ontology = metadata.ontology if metadata else None
        if not ontology:
            raise ValueError("項目尚未生成本體，無法進行章節分析")

        # 自動生成章節號
        if chapter_num is None:
            existing = self.manager.list_chapters(self.db, project_id)
            chapter_num = max((c.chapter_num for c in existing), default=0) + 1

        # 檢查重複
        existing_ch = self.manager.get_chapter(self.db, project_id, chapter_num)
        if existing_ch:
            raise ValueError(f"章節 {chapter_num} 已存在")

        # 保存章節
        chapter = self.manager.upload_chapter(self.db, project_id, chapter_num, chapter_text)
        self.db.commit()

        # 啟動異步分析
        task_id = self.manager.process_chapter_async(project_id, chapter_num, ontology)

        return {
            "project_id": project_id,
            "chapter_num": chapter_num,
            "chapter_id": chapter.id,
            "task_id": task_id,
            "status": "uploaded",
        }

    def list_chapters(self, project_id: str) -> List[Dict[str, Any]]:
        """獲取項目下所有章節列表"""
        chapters = self.manager.list_chapters(self.db, project_id)
        return [
            {
                "chapter_num": c.chapter_num,
                "status": c.status,
                "error_message": c.error_message,
                "text_length": len(c.raw_text) if c.raw_text else 0,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
            for c in chapters if c.status != "deleted"
        ]

    def delete_chapter(self, project_id: str, chapter_num: int) -> bool:
        """軟刪除章節"""
        success = self.manager.soft_delete_chapter(self.db, project_id, chapter_num)
        if success:
            self.db.commit()
        return success

    def get_graph_diff(self, project_id: str, from_ch: int, to_ch: int) -> Dict[str, Any]:
        """計算兩個章節之間的圖譜變更差異"""
        return self.graph.diff_chapters(self.db, project_id, from_ch, to_ch)
