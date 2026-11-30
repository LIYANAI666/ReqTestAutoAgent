"""测试用例版本服务：快照记录、版本查询与回滚"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from data.entities.testcase_entity import TestCaseEntity, TestCaseVersionEntity
from utils.logger import get_logger

logger = get_logger(__name__)

# 回滚时恢复的业务字段（不包含 version / 状态 / 删除标记等生命周期字段）
ROLLBACK_FIELDS = (
    "title",
    "description",
    "test_type",
    "test_method",
    "requirement_id",
    "project_id",
    "module",
    "priority",
    "preconditions",
    "steps",
    "postconditions",
    "test_data",
    "expected_result",
    "is_automated",
    "automation_code",
    "author",
    "reviewer",
    "tags",
)


class TestCaseVersionService:
    """用例版本快照管理"""

    def __init__(self, session: Session):
        self._session = session

    def record(self, case: TestCaseEntity, action: str, changed_by: str = "") -> TestCaseVersionEntity:
        """记录当前用例版本快照；同版本已存在时直接返回既有记录"""
        existing = (
            self._session.query(TestCaseVersionEntity)
            .filter(
                TestCaseVersionEntity.test_id == case.test_id,
                TestCaseVersionEntity.version == case.version,
            )
            .first()
        )
        if existing:
            return existing

        row = TestCaseVersionEntity(
            test_id=case.test_id,
            user_id=case.user_id,
            version=case.version,
            action=action,
            snapshot=case.to_dict(),
            changed_by=changed_by,
            changed_at=datetime.now(),
        )
        self._session.add(row)
        self._session.flush()
        logger.info(f"记录用例版本快照: test_id={case.test_id}, version={case.version}, action={action}")
        return row

    def list_versions(self, test_id: str) -> List[Dict[str, Any]]:
        """按版本号升序返回版本列表（不含快照内容）"""
        rows = (
            self._session.query(TestCaseVersionEntity)
            .filter(TestCaseVersionEntity.test_id == test_id)
            .order_by(TestCaseVersionEntity.version.asc())
            .all()
        )
        return [row.to_dict(include_snapshot=False) for row in rows]

    def get_version(self, test_id: str, version: int) -> Optional[TestCaseVersionEntity]:
        return (
            self._session.query(TestCaseVersionEntity)
            .filter(
                TestCaseVersionEntity.test_id == test_id,
                TestCaseVersionEntity.version == version,
            )
            .first()
        )

    def rollback(
        self,
        case: TestCaseEntity,
        target_version: int,
        changed_by: str = "",
    ) -> Dict[str, Any]:
        """回滚到指定版本：恢复业务字段 -> 版本号 +1 -> 记录 rollback 快照"""
        source = self.get_version(case.test_id, target_version)
        if not source:
            raise ValueError(f"版本不存在: {target_version}")

        snapshot = source.snapshot or {}
        for field in ROLLBACK_FIELDS:
            if field in snapshot:
                setattr(case, field, snapshot[field])

        case.version = case.version + 1
        case.updated_at = datetime.now()
        self._session.flush()

        self.record(case, "rollback", changed_by)
        logger.info(
            f"用例回滚完成: test_id={case.test_id}, target={target_version}, "
            f"new_version={case.version}"
        )
        return case.to_dict()
