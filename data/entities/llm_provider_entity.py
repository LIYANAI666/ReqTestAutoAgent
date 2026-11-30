"""
LLM 模型配置实体
API Key 仅以 Fernet 密文形式落库，对外只暴露掩码与是否存在密钥。
"""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text

from data.database import Base


class LLMProviderConfigEntity(Base):
    """用户级 AI 模型提供商配置"""

    __tablename__ = "llm_provider_configs"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(50), nullable=False, index=True)

    name = Column(String(100), nullable=False)
    provider = Column(String(50), nullable=False)
    base_url = Column(String(500))
    model_name = Column(String(200), nullable=False)

    api_key_encrypted = Column(Text)
    key_mask = Column(String(60))

    is_enabled = Column(Boolean, default=True, nullable=False)
    is_default = Column(Boolean, default=False, nullable=False)

    last_test_status = Column(String(20), default="untested")
    last_test_message = Column(Text)
    last_test_latency_ms = Column(Integer)
    last_tested_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self) -> dict:
        """序列化，绝不返回明文密钥"""
        return {
            "config_id": self.id,
            "name": self.name,
            "provider": self.provider,
            "base_url": self.base_url,
            "model_name": self.model_name,
            "has_api_key": bool(self.api_key_encrypted),
            "key_mask": self.key_mask,
            "is_enabled": bool(self.is_enabled),
            "is_default": bool(self.is_default),
            "last_test_status": self.last_test_status or "untested",
            "last_test_message": self.last_test_message,
            "last_test_latency_ms": self.last_test_latency_ms,
            "last_tested_at": self.last_tested_at.isoformat() if self.last_tested_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class LLMTaskModelEntity(Base):
    """用户级任务模型映射（analysis / generation / vision -> 模型名）"""

    __tablename__ = "user_llm_task_models"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False, unique=True, index=True)
    task_models = Column(JSON, nullable=False, default=dict)

    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "task_models": self.task_models or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
