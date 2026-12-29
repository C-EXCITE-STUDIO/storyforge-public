import json
import traceback
import threading
from flask import request, jsonify

from . import graph_bp
from ..config import Config
from ..services.graph_builder import GraphBuilderService
from ..services.text_processor import TextProcessor
from ..utils.logger import get_logger
from ..models.task import TaskManager, TaskStatus
from ..models.project import ProjectManager, ProjectStatus

# 获取日志器
logger = get_logger('storyforge.api.graph_core')


# ============== 接口2：构建图谱 ==============

@graph_bp.route('/build', methods=['POST'])
def build_graph():
    """
    接口2：根据project_id构建图谱
    """
    try:
        logger.info("=== 开始构建图谱 ===")
        
        # 解析请求
        data = request.get_json() or {}
        project_id = data.get('project_id')
        
        if not project_id:
            return jsonify({
                "success": False,
                "error": "请提供 project_id"
            }), 400
        
        # 获取项目
        project = ProjectManager.get_project(project_id)
        if not project:
            return jsonify({
                "success": False,
                "error": f"项目不存在: {project_id}"
            }), 404
        
        # 检查项目状态
        force = data.get('force', False)
        
        if project.status == ProjectStatus.CREATED:
            return jsonify({
                "success": False,
                "error": "项目尚未生成本体，请先调用 /api/ontology/generate"
            }), 400
        
        if project.status == ProjectStatus.GRAPH_BUILDING and not force:
            return jsonify({
                "success": False,
                "error": "图谱正在构建中，请勿重复提交。",
                "task_id": project.graph_build_task_id
            }), 400
        
        # 如果强制重建，重置状态
        if force and project.status in [ProjectStatus.GRAPH_BUILDING, ProjectStatus.FAILED, ProjectStatus.GRAPH_COMPLETED]:
            project.status = ProjectStatus.ONTOLOGY_GENERATED
            project.graph_id = None
            project.graph_build_task_id = None
            project.error = None
        
        # 获取配置
        graph_name = data.get('graph_name', project.name or 'StoryForge Graph')
        chunk_size = data.get('chunk_size', project.chunk_size or Config.DEFAULT_CHUNK_SIZE)
        chunk_overlap = data.get('chunk_overlap', project.chunk_overlap or Config.DEFAULT_CHUNK_OVERLAP)
        
        # 更新项目配置
        project.chunk_size = chunk_size
        project.chunk_overlap = chunk_overlap
        
        # 获取提取的文本
        text = ProjectManager.get_extracted_text(project_id)
        if not text:
            return jsonify({
                "success": False,
                "error": "未找到提取的文本内容"
            }), 400
        
        # 获取本体
        ontology = project.ontology
        if not ontology:
            return jsonify({
                "success": False,
                "error": "未找到本体定义"
            }), 400
        
        # 创建异步任务
        task_manager = TaskManager()
        task_id = task_manager.create_task(f"构建图谱: {graph_name}")
        
        # 更新项目状态
        project.status = ProjectStatus.GRAPH_BUILDING
        project.graph_build_task_id = task_id
        ProjectManager.save_project(project)
        
        # 启动后台任务
        def build_task():
            build_logger = get_logger('storyforge.build')
            try:
                build_logger.info(f"[{task_id}] 开始构建图谱...")
                task_manager.update_task(task_id, status=TaskStatus.PROCESSING, message="初始化图谱构建服务...")
                
                builder = GraphBuilderService()
                task_manager.update_task(task_id, message="文本分塊中...", progress=5)
                chunks = TextProcessor.split_text(text, chunk_size=chunk_size, overlap=chunk_overlap)
                total_chunks = len(chunks)

                task_manager.update_task(task_id, message="創建圖譜...", progress=10)
                graph_id = builder.create_graph(name=graph_name)

                project.graph_id = graph_id
                ProjectManager.save_project(project)

                def add_progress_callback(msg, progress_ratio):
                    progress = 15 + int(progress_ratio * 70)
                    task_manager.update_task(task_id, message=msg, progress=progress)

                task_manager.update_task(task_id, message=f"開始處理 {total_chunks} 個文本塊...", progress=15)

                builder.add_text_batches(graph_id, chunks, ontology=ontology, project_id=project_id, progress_callback=add_progress_callback)

                task_manager.update_task(task_id, message="獲取圖譜數據...", progress=90)
                graph_data = builder.get_graph_data(graph_id, project_id=project_id)
                
                project.status = ProjectStatus.GRAPH_COMPLETED
                ProjectManager.save_project(project)
                
                node_count = graph_data.get("node_count", 0)
                edge_count = graph_data.get("edge_count", 0)
                
                task_manager.update_task(task_id, status=TaskStatus.COMPLETED, message="图谱构建完成", progress=100, result={"project_id": project_id, "graph_id": graph_id, "node_count": node_count, "edge_count": edge_count, "chunk_count": total_chunks})
                
            except Exception as e:
                build_logger.error(f"[{task_id}] 图谱构建失败: {str(e)}")
                build_logger.debug(traceback.format_exc())
                project.status = ProjectStatus.FAILED
                project.error = str(e)
                ProjectManager.save_project(project)
                task_manager.update_task(task_id, status=TaskStatus.FAILED, message=f"构建失败: {str(e)}", error=traceback.format_exc())
        
        thread = threading.Thread(target=build_task, daemon=True)
        thread.start()
        
        return jsonify({"success": True, "data": {"project_id": project_id, "task_id": task_id, "message": "图谱构建任务已启动"}})
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ============== 图谱数据接口 ==============

@graph_bp.route('/data/<graph_id>', methods=['GET'])
def get_graph_data(graph_id: str):
    """
    获取图谱数据（节点和边）
    """
    try:
        project_id = request.args.get('project_id', '')
        builder = GraphBuilderService()
        graph_data = builder.get_graph_data(graph_id, project_id=project_id or None)
        return jsonify({"success": True, "data": graph_data})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@graph_bp.route('/delete/<graph_id>', methods=['DELETE'])
def delete_graph(graph_id: str):
    """
    删除图谱
    """
    try:
        project_id = request.args.get('project_id', '')
        builder = GraphBuilderService()
        builder.delete_graph(graph_id, project_id=project_id or None)
        return jsonify({"success": True, "message": f"图谱已删除: {graph_id}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
