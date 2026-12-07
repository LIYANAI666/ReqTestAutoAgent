"""
配置管理模块
基于Pydantic的配置管理，支持环境变量
"""
import json
import logging

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)


# 视为「未设置」的 SECRET_KEY 占位值，生产环境禁止使用
DEFAULT_SECRET_KEYS = {
    "",
    "your-secret-key-here-change-in-production",
    "change-me-in-production",
    "change-me-to-a-random-string-in-production",
}


class Settings(BaseSettings):
    """应用配置"""
    
    # 应用基础配置
    APP_NAME: str = "ReqTestAutoAgent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    TESTING: bool = False
    ENVIRONMENT: str = "development"  # development / production
    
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
    LLM_TASK_MODELS: str = ""  # 任务级模型覆盖，JSON 如 {"analysis": "deepseek-chat", "generation": "deepseek-reasoner"}
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 2000
    LLM_TIMEOUT: int = 60

    # 逻辑反转 LLM 复核轮（兜住规则法抓不到的同义/近义改写反转）
    LOGIC_CRITIC_ENABLED: bool = False

    # 访客登录（登录页「跳过登录」）：以共享访客账号签发真实 token。
    # 关闭后 /api/v1/auth/guest 返回 403，登录页也不显示入口。
    # 注意：访客可正常调用业务接口（数据落在访客账号内），会消耗 LLM 额度。
    GUEST_LOGIN_ENABLED: bool = True
    GUEST_USERNAME: str = "guest"
    # 访客沙箱：每次「跳过登录」清空该账号的业务数据，保证访客每次进来都是初始状态。
    # 访客是共享账号，不清会看到上一个访客留下的项目/用例。关闭后数据会累积。
    GUEST_RESET_ON_LOGIN: bool = True
    
    # Prompt 治理
    PROMPTS_ENABLED: bool = True  # 是否使用 config/prompts.yaml 覆盖内置模板
    PROMPTS_FILE: str = "config/prompts.yaml"  # 相对项目根目录或绝对路径

    # 数据库配置（默认 SQLite，与生产 .env.ecs 保持一致；如需 MySQL 通过 .env 覆盖）
    DATABASE_URL: str = "sqlite:///./data/reqtestagent.db"
    AUTO_MIGRATE_ON_STARTUP: bool = True  # 生产可关闭，改由发布流程执行 alembic upgrade head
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
    ALLOW_PRIVATE_LLM_ENDPOINTS: bool = False  # 允许模型地址指向内网/本机（本地 Ollama 等）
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

    def task_model_overrides(self) -> Dict[str, str]:
        """解析 LLM_TASK_MODELS；格式非法时告警并返回空映射"""
        raw = (self.LLM_TASK_MODELS or "").strip()
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("LLM_TASK_MODELS 不是合法 JSON，已忽略任务级模型映射")
            return {}
        if not isinstance(data, dict):
            logger.warning("LLM_TASK_MODELS 必须是 JSON 对象，已忽略")
            return {}
        return {
            str(key): value.strip()
            for key, value in data.items()
            if isinstance(value, str) and value.strip()
        }


# 全局配置实例
settings = Settings()


def get_settings() -> Settings:
    """获取配置实例"""
    return settings


def ensure_secure_secret_key(config: Settings) -> None:
    """生产环境强制校验 SECRET_KEY；开发/测试环境不抛错。

    Raises:
        RuntimeError: 生产环境使用默认占位值或密钥过短
    """
    if config.ENVIRONMENT.strip().lower() != "production":
        return
    if config.SECRET_KEY.strip() in DEFAULT_SECRET_KEYS:
        raise RuntimeError("生产环境必须通过环境变量设置非默认的 SECRET_KEY")
    if len(config.SECRET_KEY) < 32:
        raise RuntimeError("生产环境 SECRET_KEY 长度不得小于 32 个字符")