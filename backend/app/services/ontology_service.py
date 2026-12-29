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
            document_texts.append(text)
            all_text += f"\n\n=== {file_info['original_filename']} ===\n{text}"
            
        if not document_texts:
            ProjectManager.delete_project(project_id)
            raise ValueError("沒有成功處理任何文檔，請檢查文件格式")
            
        ProjectManager.save_extracted_text(project_id, all_text)
        
        # 3. 生成本體
        ontology = self.generator.generate(
            document_texts=document_texts,
            simulation_requirement=simulation_requirement,
            additional_context=additional_context if additional_context else None
        )
        
        # 4. 更新項目狀態與數據 (使用 Repository)
        # 注意：目前的 ProjectRepository 模式仍在演進中，這裡先確保 DB 數據一致
        project_db = self.project_repo.get_by_id(project_id)
        if project_db:
            # 這裡假定 StoryProjectDB 有相應欄位，或我們同步導回 ProjectManager
            project_obj.ontology = {
                "entity_types": ontology.get("entity_types", []),
                "edge_types": ontology.get("edge_types", [])
            }
            project_obj.analysis_summary = ontology.get("analysis_summary", "")
            project_obj.simulation_requirement = simulation_requirement
            project_obj.status = ProjectStatus.ONTOLOGY_GENERATED
            ProjectManager.save_project(project_obj)
            
        return {
            "project_id": project_id,
            "project_name": project_name,
            "ontology": project_obj.ontology,
            "analysis_summary": project_obj.analysis_summary,
            "total_text_length": len(all_text)
        }
