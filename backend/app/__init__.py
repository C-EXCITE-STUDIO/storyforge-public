"""
StoryForge Backend - Flask应用工厂
"""

import os
import warnings

# 抑制 multiprocessing resource_tracker 的警告（来自第三方库如 transformers）
# 需要在所有其他导入之前设置
warnings.filterwarnings("ignore", message=".*resource_tracker.*")

from flask import Flask, request
from flask_cors import CORS

from .config import Config
from .utils.logger import setup_logger, get_logger


def create_app(config_class=Config):
    """Flask应用工厂函数"""
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # 设置JSON编码：确保中文直接显示（而不是 \uXXXX 格式）
    # Flask >= 2.3 使用 app.json.ensure_ascii，旧版本使用 JSON_AS_ASCII 配置
    if hasattr(app, 'json') and hasattr(app.json, 'ensure_ascii'):
        app.json.ensure_ascii = False
    
    # 设置日志
    logger = setup_logger('storyforge')
    
    # 只在 reloader 子进程中打印启动信息（避免 debug 模式下打印两次）
    is_reloader_process = os.environ.get('WERKZEUG_RUN_MAIN') == 'true'
    debug_mode = app.config.get('DEBUG', False)
    should_log_startup = not debug_mode or is_reloader_process
    
    if should_log_startup:
        logger.info("=" * 50)
        logger.info("StoryForge Backend 启动中...")
        logger.info("=" * 50)
    
    origins = {"http://localhost:3000", "http://127.0.0.1:3000",
               "http://tauri.localhost", "https://tauri.localhost", "tauri://localhost"}
    CORS(app, resources={r"/api/*": {"origins": sorted(origins)}})

    @app.before_request
    def local_only():
        if request.host.split(":")[0] not in {"localhost", "127.0.0.1"}:
            return {"error": "Local access only"}, 403
        if request.origin and request.origin not in origins:
            return {"error": "Origin not allowed"}, 403

    # 注册蓝图
    from .api import (
        graph_bp, core_engine_bp, cockpit_bp, research_bp, report_bp, style_bp,
        project_bp, ontology_bp, character_bp, simulation_bp, chapter_bp, vault_bp, task_bp
    )
    app.register_blueprint(graph_bp, url_prefix='/api/graph')
    app.register_blueprint(core_engine_bp, url_prefix='/api/core_engine')
    app.register_blueprint(cockpit_bp, url_prefix='/api/cockpit')
    app.register_blueprint(research_bp, url_prefix='/api/research')
    app.register_blueprint(report_bp, url_prefix='/api/report')
    app.register_blueprint(style_bp, url_prefix='/api/style')
    
    # New Blueprints
    app.register_blueprint(project_bp, url_prefix='/api/project')
    app.register_blueprint(ontology_bp, url_prefix='/api/ontology')
    app.register_blueprint(character_bp, url_prefix='/api/character')
    app.register_blueprint(simulation_bp, url_prefix='/api/simulation')
    app.register_blueprint(chapter_bp, url_prefix='/api/chapter')
    app.register_blueprint(vault_bp, url_prefix='/api/vault')
    app.register_blueprint(task_bp, url_prefix='/api/task')
    
    from .api.workspace import workspace
    app.register_blueprint(workspace)
    from .services.editorial import editor
    app.register_blueprint(editor)

    # 健康检查
    @app.route('/health')
    def health():
        return {'status': 'ok', 'service': 'StoryForge Backend'}
    
    if should_log_startup:
        logger.info("StoryForge Backend 启动完成")
    
    return app

