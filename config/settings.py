"""
配置管理模块
基于Pydantic的配置管理，支持环境变量
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional, List


class Settings(BaseSettings):
    """应用配置"""
    
    # 应用基础配置
    APP_NAME: str = "ReqTestAutoAgent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    TESTING: bool = False
    
    # API配置
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    
    # LLM配置
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-3.5-turbo"
    LLM_BASE_URL: str = ""  # OpenAI 兼容端点，如通义千问 https://dashscope.aliyuncs.com/compatible-mode/v1
    LLM_VISION_MODEL: str = "qwen-vl-plus"  # 视觉模型（UI 原型图分析）
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 2000
    LLM_TIMEOUT: int = 60
    
    # 数据库配置（默认 SQLite，与生产 .env.ecs 保持一致；如需 MySQL 通过 .env 覆盖）
    DATABASE_URL: str = "sqlite:///./data/reqtestagent.db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    
    # FAISS配置
    FAISS_INDEX_PATH: str = "data/vector_index"
    FAISS_DIMENSION: int = 768
    FAISS_INDEX_TYPE: str = "HNSW"  # Flat, IVF, HNSW
    FAISS_M: int = 32  # HNSW参数
    FAISS_EF_CONSTRUCTION: int = 200
    FAISS_EF_SEARCH: int = 100
    
    # 测试平台配置
    TEST_PLATFORM_URL: str = ""
    TEST_PLATFORM_API_KEY: str = ""
    
    # 通知配置
    ENABLE_EMAIL: bool = False
    ENABLE_DINGTALK: bool = False
    DINGTALK_WEBHOOK: str = ""
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"
    LOG_MAX_SIZE: int = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT: int = 5
    
    # 文件上传配置
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_FILE_TYPES: list = ["pdf", "docx", "md", "txt"]
    
    # 测试方法配置
    DEFAULT_TEST_METHODS: list = ["等价类", "边界值", "场景法"]
    
    # 相似度阈值
    BUG_SIMILARITY_THRESHOLD: float = 0.7
    REQUIREMENT_SIMILARITY_THRESHOLD: float = 0.8
    
    # 安全配置
    SECRET_KEY: str = "your-secret-key-here-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS配置
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080"
    
    # Redis配置
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 50
    
    # 缓存配置
    CACHE_ENABLED: bool = True
    CACHE_DEFAULT_TTL: int = 3600  # 默认缓存时间1小时

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)


# 全局配置实例
settings = Settings()


def get_settings() -> Settings:
    """获取配置实例"""
    return settings