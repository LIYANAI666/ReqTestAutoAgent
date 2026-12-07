"""
用户默认模型配置解析
AI 调用优先使用用户在「AI 模型管理」中设为默认且已启用的配置；
未配置时返回 None，调用方回退到 .env / settings 的全局配置。
"""
from dataclasses import dataclass, field
from typing import Dict, Optional

from sqlalchemy import or_


@dataclass(frozen=True)
class UserLLMSettings:
    """已解密的用户模型配置（仅内存中使用，不落盘、不打日志）"""

    config_id: str
    base_url: str
    model: str
    api_key: str
    signature: str
    task_models: Dict[str, str] = field(default_factory=dict)


def resolve_user_llm_settings(user_id: Optional[str]) -> Optional[UserLLMSettings]:
    """读取用户默认且启用的模型配置，缺项或密钥不可解密时返回 None"""
    if not user_id:
        return None

    from data import session_scope
    from data.entities.llm_provider_entity import LLMProviderConfigEntity, LLMTaskModelEntity
    from services.llm_provider_service import get_llm_provider_service

    with session_scope() as session:
        row = (
            session.query(LLMProviderConfigEntity)
            .filter_by(user_id=user_id, is_default=True, is_enabled=True)
            # 已知测试失败的配置不要再拿去调用：否则每次生成都会带着同一个坏 Key
            # 去撞同一个错误，用户却以为「已经配好了」。
            # 未测试（untested）仍然放行，避免强制先点「测试连接」才能用。
            .filter(
                or_(
                    LLMProviderConfigEntity.last_test_status.is_(None),
                    LLMProviderConfigEntity.last_test_status != "failed",
                )
            )
            .order_by(LLMProviderConfigEntity.updated_at.desc())
            .first()
        )
        if not row:
            return None
        if not (row.base_url or "").strip() or not (row.model_name or "").strip():
            return None

        api_key = get_llm_provider_service().decrypt_key(row.api_key_encrypted)
        if not api_key:
            return None

        task_row = (
            session.query(LLMTaskModelEntity)
            .filter(LLMTaskModelEntity.user_id == user_id)
            .first()
        )
        task_models = dict(task_row.task_models or {}) if task_row else {}
        task_signature = "|".join(f"{key}={value}" for key, value in sorted(task_models.items()))

        updated = row.updated_at.isoformat() if row.updated_at else ""
        return UserLLMSettings(
            config_id=row.id,
            base_url=row.base_url.strip(),
            model=row.model_name.strip(),
            api_key=api_key,
            signature=f"{row.id}:{updated}:{task_signature}",
            task_models=task_models,
        )
