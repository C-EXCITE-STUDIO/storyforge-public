import os
import uuid
import threading
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable
from ..utils.logger import get_logger
from ..models.task import TaskManager, TaskStatus
from ..models.project import ProjectManager, Project, ProjectStatus
from ..models.database import SessionLocal
from ..repositories.project_repository import ProjectRepository
from ..services.vault_scanner import VaultScanner, VaultFileEntry
from ..utils.frontmatter_parser import parse_frontmatter
from ..services.ontology_generator import OntologyGenerator

logger = get_logger('storyforge.services.vault_service')

class VaultService:
    """Obsidian Vault 相關業務邏輯服務"""
    def __init__(self, project_repo: ProjectRepository):
        self.project_repo = project_repo
        self.task_manager = TaskManager()
        self.scanner = VaultScanner()
        self.ontology_gen = OntologyGenerator()

    @staticmethod
    def _normalize_vault_path(vault_path: str) -> str:
        """將 Windows 路徑轉換為 WSL 路徑（若在 WSL 環境下）"""
        import re
        # C:\Users\... 或 C:/Users/... → /mnt/c/Users/...
        match = re.match(r'^([A-Za-z]):[/\\](.*)$', vault_path)
        if match and os.name != "nt" and os.path.isdir("/mnt"):
            drive = match.group(1).lower()
            rest = match.group(2).replace('\\', '/')
            return f"/mnt/{drive}/{rest}"
        return vault_path

    @staticmethod
    def _resolve_path(path: str) -> str:
        """路徑不存在時，逐級嘗試繁簡體匹配目錄名"""
        if os.path.exists(path):
            return path
        try:
            import opencc
            t2s = opencc.OpenCC('t2s')
            s2t = opencc.OpenCC('s2t')
        except Exception:
            return path
        parts = path.split(os.sep)
        resolved = ''
        for i, part in enumerate(parts):
            if not part:
                resolved = os.sep
                continue
            candidate = os.path.join(resolved, part) if resolved else part
            if os.path.exists(candidate):
                resolved = candidate
                continue
            # 嘗試繁→簡、簡→繁 轉換
            parent = resolved if resolved else '.'
            if not os.path.isdir(parent):
                resolved = candidate
                continue
            part_simp = t2s.convert(part)
            part_trad = s2t.convert(part)
            for entry in os.listdir(parent):
                entry_simp = t2s.convert(entry)
                if entry_simp == part_simp or entry == part_trad or entry_simp == t2s.convert(part):
                    matched = os.path.join(parent, entry)
                    logger.info(f"路徑繁簡匹配: {candidate} → {matched}")
                    resolved = matched
                    break
            else:
                resolved = candidate
        return resolved

    def link_vault(self, project_id: str, vault_path: str) -> Dict[str, Any]:
        """建立項目與 Vault 的關聯"""
        # 去除前後空白及可能的引號（複製貼上時帶入）
        vault_path = vault_path.strip().strip('"').strip("'")
        vault_path = self._normalize_vault_path(vault_path)
        vault_path = os.path.abspath(vault_path)
        vault_path = self._resolve_path(vault_path)
        if not os.path.isdir(vault_path):
            raise ValueError(f"路徑不存在: {vault_path}")

        # 計算文件數（排除隱藏文件與系統目錄）
        md_count = 0
        for root, dirs, files in os.walk(vault_path):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            md_count += sum(1 for f in files if f.endswith('.md') and not root.endswith('.storyforge'))

        # 更新項目
        project = ProjectManager.get_project(project_id)
        if not project:
            # 項目可能由前端創建但尚未持久化到文件系統，自動創建
            logger.info(f"項目 {project_id} 不存在於文件系統，自動創建")
            now = datetime.now().isoformat()
            project = Project(
                project_id=project_id,
                name=f"Vault項目",
                status=ProjectStatus.CREATED,
                created_at=now,
                updated_at=now
            )
            # 創建項目目錄結構
            project_dir = ProjectManager._get_project_dir(project_id)
            files_dir = ProjectManager._get_project_files_dir(project_id)
            os.makedirs(project_dir, exist_ok=True)
            os.makedirs(files_dir, exist_ok=True)
            ProjectManager.save_project(project)

        project.vault_path = vault_path
        ProjectManager.save_project(project)

        # 同步更新 DB
        db_project = self.project_repo.get_by_id(project_id)
        if db_project:
            db_project.vault_path = vault_path
            self.project_repo.db.commit()

        return {
            "project_id": project_id,
            "vault_path": vault_path,
            "file_count": md_count,
        }

    def start_scan_task(self, project_id: str) -> str:
        """啟動 Vault 掃描異步任務"""
        project = ProjectManager.get_project(project_id)
        if not project or not project.vault_path:
            raise ValueError("項目不存在或尚未設定 vault 路徑")

        task_id = self.task_manager.create_task("vault_scan", {"project_id": project_id})

        def scan_worker():
            try:
                self.task_manager.update_task(task_id, status=TaskStatus.PROCESSING, message="開始掃描 vault", progress=0)
                
                with SessionLocal() as db:
                    stats = self.scanner.scan_vault(
                        db, project_id, project.vault_path,
                        ontology=project.ontology,
                        progress_callback=lambda msg, ratio: self.task_manager.update_task(
                            task_id, status=TaskStatus.PROCESSING, message=msg, progress=int(ratio * 100),
                        ),
                    )

                # Vault 掃描完成後，如果 project 尚無 graph_id，自動設置
                if not project.graph_id and stats.get("synced", 0) > 0:
                    project.graph_id = f"sfgraph_{project_id}"
                    ProjectManager.save_project(project)
                    logger.info(f"Auto-set graph_id={project.graph_id} for project {project_id}")

                self.task_manager.complete_task(task_id, result=stats)
            except Exception as e:
                logger.error(f"Vault 掃描失敗: {e}", exc_info=True)
                self.task_manager.fail_task(task_id, error=str(e))

        thread = threading.Thread(target=scan_worker, daemon=True)
        thread.start()
        return task_id

    def start_ontology_task(self, project_id: str) -> str:
        """啟動基於 Vault 內容生成本體的異步任務"""
        project = ProjectManager.get_project(project_id)
        if not project or not project.vault_path:
            raise ValueError("項目不存在或尚未設定 vault 路徑")

        task_id = self.task_manager.create_task("vault_ontology", {"project_id": project_id})

        def ontology_worker():
            try:
                self.task_manager.update_task(task_id, status=TaskStatus.PROCESSING, message="提取文件內容中", progress=10)
                
                entries = self.scanner._discover_files(project.vault_path)
                config = self.scanner._load_vault_config(project.vault_path)
                chapter_texts = []
                
                for entry in entries:
                    with open(entry.absolute_path, 'r', encoding='utf-8') as f:
                        raw = f.read()
                    parsed = parse_frontmatter(raw)
                    entry_obj = VaultFileEntry(
                        relative_path=entry.relative_path, 
                        absolute_path=entry.absolute_path, 
                        metadata=parsed.metadata, 
                        content=parsed.content
                    )
                    category = self.scanner._categorize_file(entry_obj, config)
                    if category == "chapter" and parsed.content.strip():
                        chapter_texts.append(parsed.content)

                if not chapter_texts:
                    self.task_manager.fail_task(task_id, error="未找到章節文件")
                    return

                self.task_manager.update_task(task_id, message="LLM 分析中", progress=30)
                
                # 這裡需要異步調用 LLM，但 worker 是同步線程
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(self.ontology_gen.generate(
                    document_texts=chapter_texts, 
                    simulation_requirement=project.simulation_requirement or "小說世界觀建模"
                ))
                loop.close()

                # 更新項目數據
                project.ontology = result
                project.analysis_summary = result.get("analysis_summary", "")
                project.status = ProjectStatus.ONTOLOGY_GENERATED
                ProjectManager.save_project(project)

                self.task_manager.complete_task(task_id, result=result)
            except Exception as e:
                logger.error(f"Vault 本體生成失敗: {e}", exc_info=True)
                self.task_manager.fail_task(task_id, error=str(e))

        thread = threading.Thread(target=ontology_worker, daemon=True)
        thread.start()
        return task_id

    def get_scan_status(self, project_id: str) -> Dict[str, Any]:
        """獲取 Vault 掃描狀態摘要"""
        with SessionLocal() as db:
            return self.scanner.get_scan_status(db, project_id)

    def list_files(self, project_id: str) -> List[Dict[str, Any]]:
        """列出 Vault 文件列表及其同步狀態"""
        with SessionLocal() as db:
            return self.scanner.list_vault_files(db, project_id)
