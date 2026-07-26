"""
用户草稿服务
管理用户个人信息的草稿编辑流程：草稿保存 → 确认提交 → 持久化 + 缓存同步
"""
from typing import Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from data.entities.user_entity import UserEntity, UserProfileDraftEntity
from data.database import safe_commit
from utils.redis_cache import cache_set, cache_delete
from utils.cache_decorator import CacheKeyBuilder
from utils.logger import get_logger

logger = get_logger(__name__)

# 用户信息可编辑字段（与 UserEntity 字段对应）
EDITABLE_FIELDS = [
    'username', 'nickname', 'real_name', 'department',
    'email', 'phone', 'bio', 'avatar_url'
]


class UserDraftService:
    """用户草稿服务类"""

    def __init__(self, db: Session):
        self.db = db

    def save_draft(self, user_id: str, draft_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        保存用户信息草稿（不持久化到UserEntity，仅存草稿表）

        Args:
            user_id: 用户ID
            draft_data: 草稿数据（仅包含可编辑字段）

        Returns:
            草稿数据
        """
        # 过滤仅保留可编辑字段
        filtered_data = {k: v for k, v in draft_data.items() if k in EDITABLE_FIELDS}

        existing = self.db.query(UserProfileDraftEntity).filter(
            UserProfileDraftEntity.user_id == user_id
        ).first()

        if existing:
            existing.draft_data = filtered_data
            existing.updated_at = datetime.now()
        else:
            draft = UserProfileDraftEntity(
                user_id=user_id,
                draft_data=filtered_data
            )
            self.db.add(draft)

        safe_commit(self.db)
        logger.info(f"用户草稿已保存: user_id={user_id}, fields={list(filtered_data.keys())}")
        return filtered_data

    def get_draft(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        获取用户草稿

        Args:
            user_id: 用户ID

        Returns:
            草稿数据，无草稿时返回None
        """
        draft = self.db.query(UserProfileDraftEntity).filter(
            UserProfileDraftEntity.user_id == user_id
        ).first()

        if draft and draft.draft_data:
            return draft.draft_data
        return None

    def commit_draft(self, user_id: str, token: str = None) -> Dict[str, Any]:
        """
        确认保存草稿：将草稿数据写入UserEntity并更新Redis缓存

        Args:
            user_id: 用户ID
            token: 当前访问令牌（用于更新缓存）

        Returns:
            更新后的用户信息
        """
        draft = self.db.query(UserProfileDraftEntity).filter(
            UserProfileDraftEntity.user_id == user_id
        ).first()

        if not draft or not draft.draft_data:
            raise ValueError("没有待保存的草稿")

        user = self.db.query(UserEntity).filter(
            UserEntity.user_id == user_id,
            UserEntity.is_deleted == False
        ).first()

        if not user:
            raise ValueError("用户不存在")

        # 将草稿数据写入UserEntity
        draft_data = draft.draft_data
        for field, value in draft_data.items():
            if field in EDITABLE_FIELDS and value is not None:
                setattr(user, field, value)

        user.updated_at = datetime.now()
        safe_commit(self.db)
        self.db.refresh(user)

        # 删除草稿（已提交）
        self.db.delete(draft)
        safe_commit(self.db)

        result = user.to_dict()

        # 同步更新Redis缓存
        if token:
            token_key = CacheKeyBuilder.token_key(token)
            cache_set(token_key, result, 24 * 3600)

        user_key = CacheKeyBuilder.user_key(user_id)
        cache_set(user_key, result, 24 * 3600)

        logger.info(f"用户草稿已提交: user_id={user_id}, fields={list(draft_data.keys())}")
        return result

    def discard_draft(self, user_id: str) -> bool:
        """
        丢弃草稿：删除草稿表记录，不修改UserEntity

        Args:
            user_id: 用户ID

        Returns:
            是否成功删除
        """
        draft = self.db.query(UserProfileDraftEntity).filter(
            UserProfileDraftEntity.user_id == user_id
        ).first()

        if draft:
            self.db.delete(draft)
            safe_commit(self.db)
            logger.info(f"用户草稿已丢弃: user_id={user_id}")
            return True

        logger.info(f"无草稿需要丢弃: user_id={user_id}")
        return False

    def get_merge_data(self, user_id: str) -> Dict[str, Any]:
        """
        获取合并后的用户数据（草稿覆盖原值，用于前端回显）

        Args:
            user_id: 用户ID

        Returns:
            合并后的用户数据（草稿优先）
        """
        user = self.db.query(UserEntity).filter(
            UserEntity.user_id == user_id,
            UserEntity.is_deleted == False
        ).first()

        if not user:
            raise ValueError("用户不存在")

        base_data = user.to_dict()
        draft_data = self.get_draft(user_id)

        if draft_data:
            # 草稿覆盖原值
            base_data.update(draft_data)

        return base_data