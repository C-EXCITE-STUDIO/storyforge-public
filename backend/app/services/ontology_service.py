import os
from typing import List, Dict, Any, Optional
from ..utils.file_parser import FileParser
from .text_processor import TextProcessor
from ..utils.logger import get_logger
from ..models.project import ProjectManager, ProjectStatus
from ..repositories.project_repository import ProjectRepository
from .ontology_generator import OntologyGenerator

logger = get_logger('storyforge.services.ontology_service')

class OntologyService:
    """處理文檔上傳、解析與故事本體生成的業務邏輯"""
    def __init__(self, project_repo: ProjectRepository):
        self.project_repo = project_repo
        self.generator = OntologyGenerator()

    async def process_upload_and_generate(self, 
                                          project_name: str, 
                                          simulation_requirement: str,
                                          files: List[Any],
                                          additional_context: str = "") -> Dict[str, Any]:
        """
        1. 創建項目
        2. 保存文件並提取文本
        3. 調用 LLM 生成故事本體
        4. 持久化結果並更新狀態
        """
        # 1. 創建項目基礎數據與目錄
        # 這裡為了兼容現有的文件系統存儲，仍使用 ProjectManager
        project_obj = ProjectManager.create_project(name=project_name)
        project_id = project_obj.project_id
        
        try:
            document_texts = []
            all_text = ""

            # 2. 處理文件
            for file in files:
                if not file.filename:
                    continue

                # 保存到文件系統
                file_info = ProjectManager.save_file_to_project(project_id, file, file.filename)

                # 提取文本
                text = FileParser.extract_text(file_info["path"])
                text = TextProcessor.preprocess_text(text)
                project_obj.files.append({k:v for k,v in file_info.items() if k != "path"})
                document_texts.append(text)
                all_text += f"\n\n=== {file_info['original_filename']} ===\n{text}"

            if not document_texts:
                raise ValueError("沒有成功處理任何文檔，請檢查文件格式")

            ProjectManager.save_extracted_text(project_id, all_text)

            # 3. 生成本體
            return await self._finish(project_obj, project_id, project_name, document_texts,
                                      simulation_requirement, additional_context, all_text)
        except Exception:
            self.project_repo.db.rollback()
            ProjectManager.delete_project(project_id)
            raise

    async def _finish(self, project_obj, project_id, project_name, document_texts,
                      simulation_requirement, additional_context, all_text):
        ontology = await self.generator.generate(
            document_texts=document_texts,
            simulation_requirement=simulation_requirement,
            additional_context=additional_context if additional_context else None
        )
        
        if not ontology.get("entity_types"):
            raise ValueError("未生成實體類型")
        # Keep the filesystem metadata and the SQLite foreign key identical.
        from ..models.database import StoryProjectDB
        project_obj.ontology = {k: ontology.get(k, []) for k in ("entity_types", "edge_types")}
        project_obj.total_text_length = len(all_text)
        project_obj.analysis_summary = ontology.get("analysis_summary", "")
        project_obj.simulation_requirement = simulation_requirement
        project_obj.status = ProjectStatus.ONTOLOGY_GENERATED
        db = self.project_repo.db
        db.add(StoryProjectDB(id=project_id, name=project_name,
                              global_world_rules=simulation_requirement,
                              status=project_obj.status.value))
        db.flush()
        ProjectManager.save_project(project_obj)
        db.commit()

        return {
            "project_id": project_id,
            "project_name": project_name,
            "ontology": project_obj.ontology,
            "analysis_summary": project_obj.analysis_summary,
            "total_text_length": len(all_text)
        }
