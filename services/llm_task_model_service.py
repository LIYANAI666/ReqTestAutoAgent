"""用户级任务模型映射服务

- 任务键白名单：analysis / generation / vision
- 空值表示清除该任务覆盖，回退到全局 LLM_TASK_MODELS 或用户默认模型
"""
from datetime import datetime
from typing import Dict, Optional

from utils.logger import get_logger

logger = get_logger(__name__)

ALLOWED_TASKS = ("analysis", "generation", "vision")
MAX_MODEL_LENGTH = 200


class LLMTaskModelService:
    """用户任务模型映射的读写与校验"""

    def get_map(self, user_id: str) -> Dict[str, str]:
        if not user_id:
            return {}
        from data import session_scope
        from data.entities.llm_provider_entity import LLMTaskModelEntity

        with session_scope() as session:
            row = (
                session.query(LLMTaskModelEntity)
                .filter(LLMTaskModelEntity.user_id == user_id)
                .first()
            )
            if not row:
                return {}
            return dict(row.task_models or {})

    def save_map(self, user_id: str, mapping: Dict[str, str]) -> Dict[str, str]:
        """保存任务映射：非空值覆盖，空值清除，未提交的任务保持原值"""
        self._validate(mapping)
        cleaned = self._normalize(mapping)
        cleared_keys = [
            key
            for key, value in (mapping or {}).items()
            if value is None or (isinstance(value, str) and not value.strip())
        ]

        from data import session_scope
        from data.entities.llm_provider_entity import LLMTaskModelEntity

        with session_scope() as session:
            row = (
                session.query(LLMTaskModelEntity)
                .filter(LLMTaskModelEntity.user_id == user_id)
                .first()
            )
            if row is None:
                row = LLMTaskModelEntity(
                    user_id=user_id,
                    task_models={},
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                )
                session.add(row)

            merged = dict(row.task_models or {})
            for key in cleared_keys:
                merged.pop(key, None)
            merged.update(cleaned)
            row.task_models = merged
            row.updated_at = datetime.now()
            session.flush()
            result = dict(row.task_models or {})

        logger.info(f"保存任务模型映射: user={user_id}, tasks={list(result.keys())}")
        return result

    @staticmethod
    def _validate(mapping: Optional[Dict[str, str]]) -> None:
        if mapping is None:
            return
        if not isinstance(mapping, dict):
            raise ValueError("task_models 必须是对象")

        unknown = [key for key in mapping if key not in ALLOWED_TASKS]
        if unknown:
            raise ValueError(f"不支持的任务类型: {', '.join(unknown)}")

        for task, value in mapping.items():
            if value is None:
                continue
            if not isinstance(value, str):
                raise ValueError(f"任务 {task} 的模型名必须是字符串")
            if len(value.strip()) > MAX_MODEL_LENGTH:
                raise ValueError(f"任务 {task} 的模型名长度不能超过 {MAX_MODEL_LENGTH}")

    @staticmethod
    def _normalize(mapping: Optional[Dict[str, str]]) -> Dict[str, str]:
        if mapping is None:
            return {}
        if not isinstance(mapping, dict):
            raise ValueError("task_models 必须是对象")

        unknown = [key for key in mapping if key not in ALLOWED_TASKS]
        if unknown:
            raise ValueError(f"不支持的任务类型: {', '.join(unknown)}")

        cleaned: Dict[str, str] = {}
        for task, value in mapping.items():
            if value is None:
                continue
            if not isinstance(value, str):
                raise ValueError(f"任务 {task} 的模型名必须是字符串")
            model = value.strip()
            if not model:
                continue
            if len(model) > MAX_MODEL_LENGTH:
                raise ValueError(f"任务 {task} 的模型名长度不能超过 {MAX_MODEL_LENGTH}")
            cleaned[task] = model
        return cleaned


def get_user_task_models(user_id: Optional[str]) -> Dict[str, str]:
    """读取用户任务模型映射，异常时回退空映射（不阻断主链路）"""
    if not user_id:
        return {}
    try:
        return LLMTaskModelService().get_map(user_id)
    except Exception as exc:
        logger.warning(f"读取用户任务模型失败，按未配置处理: {exc}")
        return {}
