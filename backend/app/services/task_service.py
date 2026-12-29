from typing import List, Dict, Any, Optional
from ..models.task import TaskManager

class TaskService:
    """任務狀態跟蹤業務邏輯服務"""
    def __init__(self):
        self.manager = TaskManager()

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """獲取特定任務詳情"""
        task = self.manager.get_task(task_id)
        return task.to_dict() if task else None

    def list_tasks(self, task_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """列出所有任務"""
        return self.manager.list_tasks(task_type)
