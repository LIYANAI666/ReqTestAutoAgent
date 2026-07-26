"""
测试用例草稿服务
管理测试用例的草稿编辑流程：草稿保存 → 确认提交 → 持久化 + 审计记录
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import uuid4

from sqlalchemy.orm import Session
from sqlalchemy import desc

from data.entities.testcase_entity import (
    TestCaseEntity, TestCaseDraftEntity, TestCaseAuditEntity
)
from data.database import safe_commit
from utils.logger import get_logger

logger = get_logger(__name__)


class TestCaseDraftService:
    """测试用例草稿服务类"""

    def __init__(self, db: Session):
        self.db = db

    def _generate_draft_id(self) -> str:
        """生成草稿ID"""
        return f"DRAFT-{str(uuid4())[:8].upper()}"

    def save_draft(
        self,
        user_id: str,
        draft_data: Dict[str, Any],
        test_id: Optional[str] = None,
        draft_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        保存测试用例草稿（不持久化到TestCaseEntity）

        Args:
            user_id: 用户ID
            draft_data: 草稿数据
            test_id: 关联的测试用例ID（编辑已有用例时提供）
            draft_id: 草稿ID（更新已有草稿时提供）

        Returns:
            草稿信息
        """
        if draft_id:
            # 更新已有草稿
            existing = self.db.query(TestCaseDraftEntity).filter(
                TestCaseDraftEntity.draft_id == draft_id,
                TestCaseDraftEntity.user_id == user_id
            ).first()
            if existing:
                existing.draft_data = draft_data
                existing.updated_at = datetime.now()
                safe_commit(self.db)
                return existing.to_dict()

        # 创建新草稿
        new_draft_id = self._generate_draft_id()
        draft = TestCaseDraftEntity(
            draft_id=new_draft_id,
            test_id=test_id,
            user_id=user_id,
            draft_data=draft_data,
            status="draft"
        )
        self.db.add(draft)
        safe_commit(self.db)
        logger.info(f"测试用例草稿已保存: draft_id={new_draft_id}, user_id={user_id}")
        return draft.to_dict()

    def get_drafts(self, user_id: str) -> List[Dict[str, Any]]:
        """
        获取用户所有草稿

        Args:
            user_id: 用户ID

        Returns:
            草稿列表
        """
        drafts = self.db.query(TestCaseDraftEntity).filter(
            TestCaseDraftEntity.user_id == user_id,
            TestCaseDraftEntity.status == "draft"
        ).order_by(desc(TestCaseDraftEntity.updated_at)).all()

        return [d.to_dict() for d in drafts]

    def get_draft(self, draft_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        获取单个草稿

        Args:
            draft_id: 草稿ID
            user_id: 用户ID

        Returns:
            草稿信息
        """
        draft = self.db.query(TestCaseDraftEntity).filter(
            TestCaseDraftEntity.draft_id == draft_id,
            TestCaseDraftEntity.user_id == user_id
        ).first()
        return draft.to_dict() if draft else None

    def commit_draft(
        self,
        draft_id: str,
        user_id: str,
        changed_by: str = "system"
    ) -> Dict[str, Any]:
        """
        确认保存草稿：将草稿数据写入TestCaseEntity并创建审计记录

        Args:
            draft_id: 草稿ID
            user_id: 用户ID
            changed_by: 操作人

        Returns:
            保存后的测试用例信息
        """
        draft = self.db.query(TestCaseDraftEntity).filter(
            TestCaseDraftEntity.draft_id == draft_id,
            TestCaseDraftEntity.user_id == user_id,
            TestCaseDraftEntity.status == "draft"
        ).first()

        if not draft:
            raise ValueError("草稿不存在或已保存")

        draft_data = draft.draft_data
        action = "create"

        if draft.test_id:
            # 编辑已有用例
            test_case = self.db.query(TestCaseEntity).filter(
                TestCaseEntity.test_id == draft.test_id,
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            ).first()

            if not test_case:
                raise ValueError(f"测试用例不存在: {draft.test_id}")

            # 记录变更前的数据用于审计
            old_data = test_case.to_dict()
            action = "update"

            # 更新字段
            updatable_fields = [
                'title', 'description', 'test_type', 'test_method',
                'module', 'priority', 'status', 'preconditions',
                'steps', 'expected_result', 'test_data', 'tags'
            ]
            for field in updatable_fields:
                if field in draft_data and draft_data[field] is not None:
                    setattr(test_case, field, draft_data[field])

            test_case.version = (test_case.version or 0) + 1
            test_case.updated_at = datetime.now()
            result = test_case

            # 创建审计记录
            changed_fields = {}
            for field in updatable_fields:
                if field in draft_data and draft_data[field] is not None:
                    changed_fields[field] = {
                        "old": old_data.get(field),
                        "new": draft_data[field]
                    }

            if changed_fields:
                audit = TestCaseAuditEntity(
                    test_id=draft.test_id,
                    user_id=user_id,
                    action=action,
                    changed_fields=changed_fields,
                    changed_by=changed_by
                )
                self.db.add(audit)
        else:
            # 创建新用例
            test_id = self._generate_test_id()
            test_case = TestCaseEntity(
                test_id=test_id,
                title=draft_data.get('title', '未命名用例'),
                description=draft_data.get('description', ''),
                test_type=draft_data.get('test_type', 'functional'),
                test_method=draft_data.get('test_method', 'manual'),
                module=draft_data.get('module', ''),
                priority=draft_data.get('priority', 'P2'),
                status=draft_data.get('status', 'draft'),
                preconditions=draft_data.get('preconditions', []),
                steps=draft_data.get('steps', []),
                expected_result=draft_data.get('expected_result', ''),
                test_data=draft_data.get('test_data', {}),
                tags=draft_data.get('tags', []),
                user_id=user_id,
                author=changed_by,
                version=1
            )
            self.db.add(test_case)
            result = test_case

            # 创建审计记录
            audit = TestCaseAuditEntity(
                test_id=test_id,
                user_id=user_id,
                action="create",
                changed_fields={"all": {"new": draft_data}},
                changed_by=changed_by
            )
            self.db.add(audit)

        # 标记草稿为已保存
        draft.status = "saved"
        draft.updated_at = datetime.now()

        safe_commit(self.db)

        if not draft.test_id:
            # 新创建的用例，更新草稿的test_id
            draft.test_id = result.test_id
            safe_commit(self.db)

        self.db.refresh(result)
        logger.info(f"测试用例草稿已提交: draft_id={draft_id}, test_id={result.test_id}, action={action}")
        return result.to_dict()

    def discard_draft(self, draft_id: str, user_id: str) -> bool:
        """
        丢弃草稿

        Args:
            draft_id: 草稿ID
            user_id: 用户ID

        Returns:
            是否成功删除
        """
        draft = self.db.query(TestCaseDraftEntity).filter(
            TestCaseDraftEntity.draft_id == draft_id,
            TestCaseDraftEntity.user_id == user_id
        ).first()

        if draft:
            self.db.delete(draft)
            safe_commit(self.db)
            logger.info(f"测试用例草稿已丢弃: draft_id={draft_id}")
            return True

        return False

    def _generate_test_id(self) -> str:
        """生成测试用例ID"""
        count = self.db.query(TestCaseEntity).count()
        return f"TC-{count + 1:04d}"

    def get_audit_history(self, test_id: str, user_id: str) -> List[Dict[str, Any]]:
        """
        获取测试用例的修改历史

        Args:
            test_id: 测试用例ID
            user_id: 用户ID

        Returns:
            审计记录列表
        """
        audits = self.db.query(TestCaseAuditEntity).filter(
            TestCaseAuditEntity.test_id == test_id,
            TestCaseAuditEntity.user_id == user_id
        ).order_by(desc(TestCaseAuditEntity.changed_at)).all()

        return [a.to_dict() for a in audits]