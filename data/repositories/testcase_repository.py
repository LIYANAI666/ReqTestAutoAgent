"""
测试用例Repository层
提供测试用例的CRUD操作
"""
from typing import Any, Dict, List, Optional, Type
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

from data.repositories.base import BaseRepository, FilterCondition, PageResult
from data.entities.testcase_entity import (
    TestCaseEntity,
    TestSuiteEntity,
    TestRunEntity,
    TestExecutionEntity,
    TestCaseAuditEntity
)

# 为了保持向后兼容性，将实体类导出为Model
TestCaseModel = TestCaseEntity
from core.models.base import TestCaseType, Priority, TestCaseStatus


class TestCaseRepository(BaseRepository[TestCaseEntity]):
    """测试用例仓储"""
    
    def __init__(self, session: Session):
        super().__init__(session, TestCaseEntity)
    
    def create(self, entity: TestCaseEntity) -> TestCaseEntity:
        """创建测试用例"""
        self._session.add(entity)
        self._safe_flush()
        
        # 记录审计日志
        self._create_audit(entity, "create")
        
        return entity
    
    def update(self, entity: TestCaseEntity) -> TestCaseEntity:
        """更新测试用例"""
        # 获取更新前的字段值
        existing = self.get_by_id(entity.id)
        changed_fields = self._get_changed_fields(existing, entity) if existing else {}
        
        # 更新实体
        self._session.merge(entity)
        self._safe_flush()
        
        # 记录审计日志
        if changed_fields:
            self._create_audit(entity, "update", changed_fields)
        
        return entity
    
    def delete(self, id: Any) -> bool:
        """软删除测试用例"""
        entity = self.get_by_id(id)
        if entity:
            entity.is_deleted = True
            entity.deleted_at = datetime.now()
            self._safe_flush()
            
            # 记录审计日志
            self._create_audit(entity, "delete")
            
            return True
        return False
    
    def restore(self, id: Any) -> bool:
        """恢复已删除的测试用例"""
        entity = self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.id == id, TestCaseEntity.is_deleted == True)
        ).first()
        
        if entity:
            entity.is_deleted = False
            entity.deleted_at = None
            self._safe_flush()
            
            # 记录审计日志
            self._create_audit(entity, "restore")
            
            return True
        return False
    
    def get_by_id(self, id: Any) -> Optional[TestCaseEntity]:
        """根据ID获取测试用例（排除已删除）"""
        return self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.id == id, TestCaseEntity.is_deleted == False)
        ).first()
    
    def get_by_test_id(self, test_id: str) -> Optional[TestCaseEntity]:
        """根据测试用例ID获取（如 TC-001）"""
        return self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.test_id == test_id, TestCaseEntity.is_deleted == False)
        ).first()
    
    def get_all(self) -> List[TestCaseEntity]:
        """获取所有未删除的测试用例"""
        return self._session.query(TestCaseEntity).filter(
            TestCaseEntity.is_deleted == False
        ).order_by(TestCaseEntity.created_at.desc()).all()
    
    def find_by_project(self, project_id: str) -> List[TestCaseEntity]:
        """根据项目ID查询测试用例"""
        return self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.project_id == project_id, TestCaseEntity.is_deleted == False)
        ).order_by(TestCaseEntity.created_at.desc()).all()
    
    def find_by_requirement(self, requirement_id: str) -> List[TestCaseEntity]:
        """根据需求ID查询测试用例"""
        return self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.requirement_id == requirement_id, TestCaseEntity.is_deleted == False)
        ).order_by(TestCaseEntity.created_at.desc()).all()
    
    def find_by_type(self, test_type: TestCaseType) -> List[TestCaseEntity]:
        """根据测试类型查询测试用例"""
        return self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.test_type == test_type, TestCaseEntity.is_deleted == False)
        ).order_by(TestCaseEntity.created_at.desc()).all()
    
    def find_by_priority(self, priority: Priority) -> List[TestCaseEntity]:
        """根据优先级查询测试用例"""
        return self._session.query(TestCaseEntity).filter(
            and_(TestCaseEntity.priority == priority, TestCaseEntity.is_deleted == False)
        ).order_by(TestCaseEntity.created_at.desc()).all()
    
    def search(self, keyword: str) -> List[TestCaseEntity]:
        """模糊搜索测试用例"""
        return self._session.query(TestCaseEntity).filter(
            and_(
                or_(
                    TestCaseEntity.title.like(f"%{keyword}%"),
                    TestCaseEntity.description.like(f"%{keyword}%"),
                    TestCaseEntity.test_id.like(f"%{keyword}%")
                ),
                TestCaseEntity.is_deleted == False
            )
        ).order_by(TestCaseEntity.created_at.desc()).all()
    
    def get_stats_by_type(self, project_id: Optional[str] = None,
                          user_id: Optional[str] = None) -> Dict[str, int]:
        """按测试类型统计数量"""
        query = self._session.query(
            TestCaseEntity.test_type,
            func.count(TestCaseEntity.id)
        ).filter(TestCaseEntity.is_deleted == False)
        
        if project_id:
            query = query.filter(TestCaseEntity.project_id == project_id)
        if user_id:
            query = query.filter(TestCaseEntity.user_id == user_id)
        
        results = query.group_by(TestCaseEntity.test_type).all()
        return {str(row[0]): row[1] for row in results}
    
    def get_stats_by_priority(self, project_id: Optional[str] = None,
                              user_id: Optional[str] = None) -> Dict[str, int]:
        """按优先级统计数量"""
        query = self._session.query(
            TestCaseEntity.priority,
            func.count(TestCaseEntity.id)
        ).filter(TestCaseEntity.is_deleted == False)
        
        if project_id:
            query = query.filter(TestCaseEntity.project_id == project_id)
        if user_id:
            query = query.filter(TestCaseEntity.user_id == user_id)
        
        results = query.group_by(TestCaseEntity.priority).all()
        return {str(row[0]): row[1] for row in results}
    
    def _create_audit(self, entity: TestCaseEntity, action: str, changed_fields: Dict = None):
        """创建审计日志（带安全flush，避免commit时死锁）"""
        audit = TestCaseAuditEntity(
            test_id=entity.test_id,
            user_id=getattr(entity, 'user_id', None) or 'system',
            action=action,
            changed_fields=changed_fields or {},
            changed_by=getattr(entity, 'author', None) or 'system',
            changed_at=datetime.now(),
            ip_address=getattr(entity, 'ip_address', None) or '127.0.0.1'
        )
        self._session.add(audit)
        self._safe_flush()
    
    def _get_changed_fields(self, old_entity: TestCaseEntity, new_entity: TestCaseEntity) -> Dict:
        """获取变更的字段"""
        changed = {}
        fields_to_compare = [
            'title', 'description', 'test_type', 'test_method', 'requirement_id',
            'project_id', 'module', 'priority', 'status', 'preconditions',
            'steps', 'postconditions', 'test_data', 'expected_result',
            'is_automated', 'automation_code', 'author', 'reviewer', 'tags',
            'needs_update', 'update_reason'
        ]
        
        for field in fields_to_compare:
            old_value = getattr(old_entity, field, None)
            new_value = getattr(new_entity, field, None)
            if old_value != new_value:
                changed[field] = {
                    'old': old_value,
                    'new': new_value
                }
        
        return changed


class TestSuiteRepository(BaseRepository[TestSuiteEntity]):
    """测试套件仓储"""
    
    def __init__(self, session: Session):
        super().__init__(session, TestSuiteEntity)
    
    def create(self, entity: TestSuiteEntity) -> TestSuiteEntity:
        self._session.add(entity)
        self._safe_flush()
        return entity
    
    def update(self, entity: TestSuiteEntity) -> TestSuiteEntity:
        self._session.merge(entity)
        self._safe_flush()
        return entity
    
    def delete(self, id: Any) -> bool:
        entity = self.get_by_id(id)
        if entity:
            entity.is_deleted = True
            entity.deleted_at = datetime.now()
            self._safe_flush()
            return True
        return False
    
    def get_by_id(self, id: Any) -> Optional[TestSuiteEntity]:
        return self._session.query(TestSuiteEntity).filter(
            and_(TestSuiteEntity.id == id, TestSuiteEntity.is_deleted == False)
        ).first()
    
    def get_by_suite_id(self, suite_id: str) -> Optional[TestSuiteEntity]:
        return self._session.query(TestSuiteEntity).filter(
            and_(TestSuiteEntity.suite_id == suite_id, TestSuiteEntity.is_deleted == False)
        ).first()
    
    def get_all(self) -> List[TestSuiteEntity]:
        return self._session.query(TestSuiteEntity).filter(
            TestSuiteEntity.is_deleted == False
        ).order_by(TestSuiteEntity.created_at.desc()).all()
    
    def find_by_project(self, project_id: str) -> List[TestSuiteEntity]:
        return self._session.query(TestSuiteEntity).filter(
            and_(TestSuiteEntity.project_id == project_id, TestSuiteEntity.is_deleted == False)
        ).order_by(TestSuiteEntity.created_at.desc()).all()


class TestRunRepository(BaseRepository[TestRunEntity]):
    """测试运行仓储"""
    
    def __init__(self, session: Session):
        super().__init__(session, TestRunEntity)
    
    def create(self, entity: TestRunEntity) -> TestRunEntity:
        self._session.add(entity)
        self._safe_flush()
        return entity
    
    def update(self, entity: TestRunEntity) -> TestRunEntity:
        self._session.merge(entity)
        self._safe_flush()
        return entity
    
    def delete(self, id: Any) -> bool:
        entity = self.get_by_id(id)
        if entity:
            self._session.delete(entity)
            self._safe_flush()
            return True
        return False
    
    def get_by_id(self, id: Any) -> Optional[TestRunEntity]:
        return self._session.query(TestRunEntity).filter(TestRunEntity.id == id).first()
    
    def get_by_run_id(self, run_id: str) -> Optional[TestRunEntity]:
        return self._session.query(TestRunEntity).filter(TestRunEntity.run_id == run_id).first()
    
    def get_all(self) -> List[TestRunEntity]:
        return self._session.query(TestRunEntity).order_by(TestRunEntity.created_at.desc()).all()

    def find_by_user(self, user_id: str) -> List[TestRunEntity]:
        return self._session.query(TestRunEntity).filter(
            TestRunEntity.user_id == user_id
        ).order_by(TestRunEntity.created_at.desc()).all()
    
    def find_by_suite(self, suite_id: str) -> List[TestRunEntity]:
        return self._session.query(TestRunEntity).filter(
            TestRunEntity.suite_id == suite_id
        ).order_by(TestRunEntity.created_at.desc()).all()


class TestExecutionRepository(BaseRepository[TestExecutionEntity]):
    """测试执行记录仓储"""
    
    def __init__(self, session: Session):
        super().__init__(session, TestExecutionEntity)
    
    def create(self, entity: TestExecutionEntity) -> TestExecutionEntity:
        self._session.add(entity)
        self._safe_flush()
        return entity
    
    def update(self, entity: TestExecutionEntity) -> TestExecutionEntity:
        self._session.merge(entity)
        self._safe_flush()
        return entity
    
    def delete(self, id: Any) -> bool:
        entity = self.get_by_id(id)
        if entity:
            self._session.delete(entity)
            self._safe_flush()
            return True
        return False
    
    def get_by_id(self, id: Any) -> Optional[TestExecutionEntity]:
        return self._session.query(TestExecutionEntity).filter(TestExecutionEntity.id == id).first()
    
    def get_all(self) -> List[TestExecutionEntity]:
        return self._session.query(TestExecutionEntity).order_by(TestExecutionEntity.executed_at.desc()).all()
    
    def find_by_test(self, test_id: str) -> List[TestExecutionEntity]:
        return self._session.query(TestExecutionEntity).filter(
            TestExecutionEntity.test_id == test_id
        ).order_by(TestExecutionEntity.executed_at.desc()).all()
    
    def find_by_run(self, run_id: str) -> List[TestExecutionEntity]:
        return self._session.query(TestExecutionEntity).filter(
            TestExecutionEntity.run_id == run_id
        ).order_by(TestExecutionEntity.executed_at.desc()).all()

    def find_by_user(self, user_id: str) -> List[TestExecutionEntity]:
        return self._session.query(TestExecutionEntity).filter(
            TestExecutionEntity.user_id == user_id
        ).order_by(TestExecutionEntity.executed_at.desc()).all()
    
    def get_run_summary(self, run_id: str) -> Dict[str, int]:
        """获取测试运行的执行摘要"""
        results = self._session.query(
            TestExecutionEntity.status,
            func.count(TestExecutionEntity.id)
        ).filter(TestExecutionEntity.run_id == run_id).group_by(TestExecutionEntity.status).all()
        
        summary = {'passed': 0, 'failed': 0, 'blocked': 0}
        for status, count in results:
            if status.lower() in summary:
                summary[status.lower()] = count
        
        return summary


# 导出所有仓储类
__all__ = [
    "TestCaseRepository",
    "TestSuiteRepository",
    "TestRunRepository",
    "TestExecutionRepository"
]