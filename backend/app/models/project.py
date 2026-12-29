"""
项目上下文管理
用于在服务端持久化项目状态，避免前端在接口间传递大量数据
"""

from pathlib import Path
from dataclasses import fields
import re
import os
import json
import uuid
import shutil
from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum
from dataclasses import dataclass, field, asdict
from ..config import Config


class ProjectStatus(str, Enum):
    """项目状态"""
    CREATED = "created"              # 刚创建，文件已上传
    ONTOLOGY_GENERATED = "ontology_generated"  # 本体已生成
    GRAPH_BUILDING = "graph_building"    # 图谱构建中
    GRAPH_COMPLETED = "graph_completed"  # 图谱构建完成
    FAILED = "failed"                # 失败


@dataclass
class Project:
    """项目数据模型"""
    project_id: str
    name: str
    status: ProjectStatus
    created_at: str
    updated_at: str
    
    # 文件信息
    files: List[Dict[str, str]] = field(default_factory=list)  # [{filename, path, size}]
    total_text_length: int = 0
    
    # 本体信息（接口1生成后填充）
    ontology: Optional[Dict[str, Any]] = None
    analysis_summary: Optional[str] = None
    
    # 图谱信息（接口2完成后填充）
    graph_id: Optional[str] = None
    graph_build_task_id: Optional[str] = None
    
    # 配置
    simulation_requirement: Optional[str] = None
    chunk_size: int = 500
    chunk_overlap: int = 50
    
    # 錯誤信息
    error: Optional[str] = None

    # Obsidian vault 路徑
    vault_path: Optional[str] = None
    
    # 持久化數據（從 DB 聚合）
    profiles: List[Dict[str, Any]] = field(default_factory=list)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    audit_report: Optional[Dict[str, Any]] = None
    versions: List[Dict[str, Any]] = field(default_factory=list)

    # DB 聚合計數（不在文件系統持久化）
    nodes: int = 0
    edges: int = 0
    chars: int = 0

    def to_dict(self):
        record = asdict(self)
        record["status"] = ProjectStatus(self.status).value
        return record

    @classmethod
    def from_dict(cls, data):
        known = {f.name for f in fields(cls)}
        values = {key: value for key, value in data.items() if key in known}
        values["status"] = ProjectStatus(values["status"])
        return cls(**values)


class ProjectManager:
    """Each manuscript has an independent directory and atomic metadata file."""
    PROJECTS_DIR = Path(Config.UPLOAD_FOLDER) / "projects"

    @classmethod
    def _get_project_dir(cls, project_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", project_id):
            raise ValueError("Invalid project ID")
        root = Path(cls.PROJECTS_DIR).resolve()
        location = root / project_id
        if location.resolve() != location:
            raise ValueError("Unexpected project link")
        return str(location)

    @classmethod
    def _get_project_files_dir(cls, project_id):
        return str(Path(cls._get_project_dir(project_id)) / "files")

    @classmethod
    def create_project(cls, name="Untitled"):
        key = "proj_" + uuid.uuid4().hex[:12]
        Path(cls._get_project_files_dir(key)).mkdir(parents=True)
        now = datetime.now().isoformat()
        model = Project(key, name, ProjectStatus.CREATED, now, now)
        cls.save_project(model)
        return model

    @classmethod
    def save_project(cls, project):
        folder = Path(cls._get_project_dir(project.project_id))
        project.updated_at = datetime.now().isoformat()
        pending = folder / (uuid.uuid4().hex + ".tmp")
        pending.write_text(json.dumps(project.to_dict(), ensure_ascii=False, indent=2), encoding="utf8")
        pending.replace(folder / "project.json")

    @classmethod
    def get_project(cls, project_id):
        source = Path(cls._get_project_dir(project_id)) / "project.json"
        if not source.is_file():
            return None
        record = Project.from_dict(json.loads(source.read_text(encoding="utf8")))
        if record.project_id != project_id:
            raise ValueError("Inconsistent manuscript identity")
        return record

    @classmethod
    def list_projects(cls, limit=50):
        items = []
        for file in Path(cls.PROJECTS_DIR).glob("proj_*/project.json"):
            try:
                item = cls.get_project(file.parent.name)
                if item:
                    items.append(item)
            except (OSError, ValueError, TypeError, KeyError):
                continue
        return sorted(items, key=lambda item: item.created_at, reverse=True)[:max(limit, 0)]

    @classmethod
    def delete_project(cls, project_id):
        folder = Path(cls._get_project_dir(project_id))
        if not project_id.startswith("proj_") or not (folder / "project.json").is_file():
            return False
        shutil.rmtree(folder)
        return True

    @classmethod
    def save_file_to_project(cls, project_id, file_storage, original_filename):
        target = Path(cls._get_project_files_dir(project_id)) / (uuid.uuid4().hex + Path(original_filename).suffix.lower())
        file_storage.save(str(target))
        return dict(original_filename=original_filename, saved_filename=target.name,
                    size=target.stat().st_size, path=str(target))

    @classmethod
    def save_extracted_text(cls, project_id, text):
        (Path(cls._get_project_dir(project_id)) / "extracted_text.txt").write_text(text, encoding="utf8")

    @classmethod
    def get_extracted_text(cls, project_id):
        file = Path(cls._get_project_dir(project_id)) / "extracted_text.txt"
        return file.read_text(encoding="utf8") if file.is_file() else None

    @classmethod
    def get_project_files(cls, project_id):
        return [str(p) for p in Path(cls._get_project_files_dir(project_id)).iterdir() if p.is_file()]
