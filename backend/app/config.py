"""
配置管理
统一从项目根目录的 .env 文件加载配置
"""

import os
from dotenv import load_dotenv

# 加载项目根目录的 .env 文件
project_root_env = os.path.join(os.path.dirname(__file__), '../../.env')

if os.path.exists(project_root_env):
    load_dotenv(project_root_env, override=True)
else:
    # 如果根目录没有 .env，尝试加载环境变量（用于生产环境）
    load_dotenv(override=True)


class Config:
    """Flask配置类"""
    
    # Flask配置
    SECRET_KEY = os.environ.get('SECRET_KEY', 'storyforge-change-me-in-production')
    DEBUG = os.environ.get('FLASK_DEBUG', 'True').lower() == 'true'
    
    # JSON配置 - 禁用ASCII转义，让中文直接显示（而不是 \uXXXX 格式）
    JSON_AS_ASCII = False
    
    # LLM配置（统一使用OpenAI格式）
    LLM_API_KEY = os.environ.get('LLM_API_KEY')
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://api.openai.com/v1')
    LLM_MODEL_NAME = os.environ.get('LLM_MODEL_NAME', 'gpt-4o-mini')
    LLM_TIMEOUT = int(os.environ.get('LLM_TIMEOUT', '120')) # 默認 120 秒超時

    # 運行時配置
    ASYNC_MODE = os.environ.get('ASYNC_MODE', 'threading') # 'threading' | 'gevent' | 'eventlet'

    # 模型分層配置 (Model Tiering)
    MODEL_TIERS = {
        "TIER_0_REASONING": os.environ.get('MODEL_T0', 'gpt-4o'),       # 架構、導演、邏輯核心
        "TIER_0_CREATIVE": os.environ.get('MODEL_T0_C', 'gpt-4o'),     # 敘事主筆 (可選更具文學性的模型)
        "TIER_1": os.environ.get('MODEL_T1', 'gpt-4o'),                # 主角 (高共情、高品質)
        "TIER_2": os.environ.get('MODEL_T2', 'gpt-4o-mini'),           # 配角 (標準)
        "TIER_3": os.environ.get('MODEL_T3', 'gpt-4o-mini'),           # 龍套/群演 (快速)
    }

    # 併發限流配置
    ENABLE_CONCURRENCY_LIMIT = os.environ.get('ENABLE_CONCURRENCY_LIMIT', 'True').lower() == 'true'
    MAX_CONCURRENT_REQUESTS = int(os.environ.get('MAX_CONCURRENT_REQUESTS', '5'))

    # JSON 模型配置（用於 expect_json=True 的調用，雙模型路由）
    LLM_JSON_API_KEY = os.environ.get('LLM_JSON_API_KEY')
    LLM_JSON_BASE_URL = os.environ.get('LLM_JSON_BASE_URL')
    LLM_JSON_MODEL_NAME = os.environ.get('LLM_JSON_MODEL_NAME')

    # 本地模型配置 (預留接口)
    LOCAL_MODEL_ENABLED = os.environ.get('LOCAL_MODEL_ENABLED', 'False').lower() == 'true'
    LOCAL_MODEL_URL = os.environ.get('LOCAL_MODEL_URL', 'http://localhost:8080/v1')
    
    # 已遷移至本地 SQLite，不需要外部 API Key
    # 文件上传配置
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '../uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'md', 'txt', 'markdown'}
    
    # 文本处理配置
    DEFAULT_CHUNK_SIZE = 500  # 默认切块大小
    DEFAULT_CHUNK_OVERLAP = 50  # 默认重叠大小
    


    @classmethod
    def validate(cls):
        """验证必要配置"""
        errors = []
        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY 未配置")
        return errors

