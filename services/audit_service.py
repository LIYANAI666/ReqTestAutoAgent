"""
审计日志服务
提供测试用例CRUD操作的审计日志记录功能
"""
from typing import Any, Dict, List, Optional
from datetime import datetime

from sqlalchemy.orm import Session

from data.entities.testcase_entity import TestCaseAuditEntity
from utils.logger import get_logger

logger = get_logger(__name__)


class AuditService:
    """审计日志服务类"""

    def __init__(self, session: Session):
        """
        初始化审计服务

        Args:
            session: SQLAlchemy数据库会话
        """
        self._session = session

    def log_create(
        self,
        test_id: str,
        user_id: str,
        username: str,
        ip_address: str,
        fields: Dict[str, Any]
    ) -> TestCaseAuditEntity:
        """
        记录创建操作

        Args:
            test_id: 测试用例ID
            user_id: 操作用户ID
            username: 操作用户名
            ip_address: 操作IP地址
            fields: 创建时的字段值

        Returns:
            审计日志实体
        """
        audit = TestCaseAuditEntity(
            test_id=test_id,
            user_id=user_id,
            action="create",
            changed_fields={
                "user_id": user_id,
                "fields": fields
            },
            changed_by=username,
            changed_at=datetime.now(),
            ip_address=ip_address
        )
        self._session.add(audit)
        self._session.flush()
        logger.info(f"审计日志-创建: test_id={test_id}, user_id={user_id}")
        return audit

    def log_update(
        self,
        test_id: str,
        user_id: str,
        username: str,
        ip_address: str,
        old_data: Dict[str, Any],
        new_data: Dict[str, Any]
    ) -> Optional[TestCaseAuditEntity]:
        """
        记录更新操作，自动计算差异

        Args:
            test_id: 测试用例ID
            user_id: 操作用户ID
            username: 操作用户名
            ip_address: 操作IP地址
            old_data: 更新前的数据字典
            new_data: 更新后的数据字典

        Returns:
            审计日志实体，无变更时返回None
        """
        diff = self._compute_diff(old_data, new_data)
        if not diff:
            return None

        audit = TestCaseAuditEntity(
            test_id=test_id,
            user_id=user_id,
            action="update",
            changed_fields={
                "user_id": user_id,
                "changes": diff
            },
            changed_by=username,
            changed_at=datetime.now(),
            ip_address=ip_address
        )
        self._session.add(audit)
        self._session.flush()
        logger.info(f"审计日志-更新: test_id={test_id}, changed_fields={list(diff.keys())}")
        return audit

    def log_delete(
        self,
        test_id: str,
        user_id: str,
        username: str,
        ip_address: str
    ) -> TestCaseAuditEntity:
        """
        记录删除操作

        Args:
            test_id: 测试用例ID
            user_id: 操作用户ID
            username: 操作用户名
            ip_address: 操作IP地址

        Returns:
            审计日志实体
        """
        audit = TestCaseAuditEntity(
            test_id=test_id,
            user_id=user_id,
            action="delete",
            changed_fields={
                "user_id": user_id
            },
            changed_by=username,
            changed_at=datetime.now(),
            ip_address=ip_address
        )
        self._session.add(audit)
        self._session.flush()
        logger.info(f"审计日志-删除: test_id={test_id}, user_id={user_id}")
        return audit

    def log_restore(
        self,
        test_id: str,
        user_id: str,
        username: str,
        ip_address: str
    ) -> TestCaseAuditEntity:
        """
        记录恢复操作

        Args:
            test_id: 测试用例ID
            user_id: 操作用户ID
            username: 操作用户名
            ip_address: 操作IP地址

        Returns:
            审计日志实体
        """
        audit = TestCaseAuditEntity(
            test_id=test_id,
            user_id=user_id,
            action="restore",
            changed_fields={
                "user_id": user_id
            },
            changed_by=username,
            changed_at=datetime.now(),
            ip_address=ip_address
        )
        self._session.add(audit)
        self._session.flush()
        logger.info(f"审计日志-恢复: test_id={test_id}, user_id={user_id}")
        return audit

    def get_audit_history(self, test_id: str) -> List[Dict[str, Any]]:
        """
        获取测试用例的审计历史记录

        Args:
            test_id: 测试用例ID

        Returns:
            审计记录列表（按时间倒序）
        """
        audits = (
            self._session.query(TestCaseAuditEntity)
            .filter(TestCaseAuditEntity.test_id == test_id)
            .order_by(TestCaseAuditEntity.changed_at.desc())
            .all()
        )
        return [audit.to_dict() for audit in audits]

    def _compute_diff(
        self,
        old_data: Dict[str, Any],
        new_data: Dict[str, Any]
    ) -> Dict[str, Dict[str, Any]]:
        """
        计算两个字典之间的差异

        Args:
            old_data: 旧数据字典
            new_data: 新数据字典

        Returns:
            差异字典，格式为 {field: {"old": old_value, "new": new_value}}
        """
        diff = {}
        all_keys = set(old_data.keys()) | set(new_data.keys())

        for key in all_keys:
            old_value = old_data.get(key)
            new_value = new_data.get(key)

            if old_value != new_value:
                diff[key] = {
                    "old": self._serialize_value(old_value),
                    "new": self._serialize_value(new_value)
                }

        return diff

    @staticmethod
    def _serialize_value(value: Any) -> Any:
        """序列化值，处理不可JSON序列化的类型"""
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool, list, dict)):
            return value
        if hasattr(value, 'value'):
            return value.value
        return str(value)