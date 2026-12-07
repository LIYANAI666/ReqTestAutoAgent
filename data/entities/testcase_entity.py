"""
测试用例数据库实体模型
定义测试用例相关的SQLAlchemy实体类
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, Boolean, JSON, Float, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

from data.database import Base
from core.models.base import (
    TestCaseType, TestMethod, Priority, TestCaseStatus, Status
)


def _safe_enum_value(val):
    """安全获取枚举值，兼容Enum和String类型"""
    return val.value if hasattr(val, 'value') else val


class TestCaseEntity(Base):
    """测试用例实体"""
    __tablename__ = "test_cases"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50), unique=True, index=True, nullable=False)  # 如 TC-001
    title = Column(String(200), nullable=False)
    description = Column(Text)
    
    # 测试类型和方法（使用VARCHAR避免ENUM扩展性问题）
    test_type = Column(String(50), nullable=False)
    test_method = Column(String(50), nullable=False)
    
    # 关联信息
    requirement_id = Column(String(50))
    project_id = Column(String(50))
    version_id = Column(String(50), index=True)   # 归属项目版本（迭代）
    module = Column(String(100))

    # V2 追溯字段（AI 生成用例直接写入本表，P0-3）
    case_no = Column(String(50), index=True)            # 用例编号（analysis 内唯一）
    analysis_id = Column(String(50), index=True)        # 来源分析ID
    main_function = Column(String(200))                 # 主功能
    sub_function = Column(String(200))                  # 子功能
    test_point_id = Column(String(100), index=True)     # 来源测试点稳定ID
    mindmap_version_id = Column(String(50), index=True)  # 生成时的脑图版本
    source_refs = Column(JSON)                          # 来源引用
    generation_task_id = Column(String(50), index=True)  # 分批生成任务ID
    test_result = Column(String(50), default="未执行")   # 测试结果
    
    # 优先级和状态
    priority = Column(Enum(Priority), nullable=False)
    status = Column(Enum(TestCaseStatus), nullable=False)
    
    # 用户隔离
    user_id = Column(String(50), nullable=False, index=True)  # 所属用户ID
    
    # 测试内容（使用JSON存储复杂结构）
    preconditions = Column(JSON)  # 前置条件列表
    steps = Column(JSON)  # 测试步骤数组
    postconditions = Column(JSON)  # 后置条件列表
    test_data = Column(JSON)  # 测试数据
    expected_result = Column(Text)
    
    # 执行信息
    is_automated = Column(Boolean, default=False)
    automation_code = Column(Text)  # 生成的自动化代码
    
    # 元数据
    author = Column(String(100))
    reviewer = Column(String(100))
    tags = Column(JSON)  # 标签列表
    
    # 变更追踪
    needs_update = Column(Boolean, default=False)
    update_reason = Column(String(500))
    
    # 乐观锁版本号
    version = Column(Integer, default=1, nullable=False)
    
    # 软删除
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now)
    
    # 关系定义
    executions = relationship("TestExecutionEntity", back_populates="test_case")
    suites = relationship("SuiteCaseRelation", back_populates="test_case")
    audits = relationship("TestCaseAuditEntity", back_populates="test_case")
    
    # 索引
    __table_args__ = (
        Index('ix_test_cases_project_test_id', 'project_id', 'test_id'),
        Index('ix_test_cases_priority', 'priority'),
        Index('ix_test_cases_status', 'status'),
        Index('ix_test_cases_test_type', 'test_type'),
        Index('ix_test_cases_is_deleted', 'is_deleted'),
    )
    
    def __repr__(self):
        return f"<TestCaseEntity(test_id={self.test_id}, title={self.title})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "test_id": self.test_id,
            "title": self.title,
            "description": self.description,
            "test_type": _safe_enum_value(self.test_type),
            "test_method": _safe_enum_value(self.test_method),
            "requirement_id": self.requirement_id,
            "project_id": self.project_id,
            "version_id": self.version_id,
            "module": self.module,
            "case_no": self.case_no,
            "analysis_id": self.analysis_id,
            "main_function": self.main_function,
            "sub_function": self.sub_function,
            "test_point_id": self.test_point_id,
            "mindmap_version_id": self.mindmap_version_id,
            "source_refs": self.source_refs,
            "generation_task_id": self.generation_task_id,
            "test_result": self.test_result,
            "priority": _safe_enum_value(self.priority),
            "status": _safe_enum_value(self.status),
            "preconditions": self.preconditions,
            "steps": self.steps,
            "postconditions": self.postconditions,
            "test_data": self.test_data,
            "expected_result": self.expected_result,
            "is_automated": self.is_automated,
            "automation_code": self.automation_code,
            "author": self.author,
            "reviewer": self.reviewer,
            "tags": self.tags,
            "needs_update": self.needs_update,
            "update_reason": self.update_reason,
            "is_deleted": self.is_deleted,
            "version": self.version,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class TestSuiteEntity(Base):
    """测试套件实体"""
    __tablename__ = "test_suites"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    suite_id = Column(String(50), unique=True, index=True, nullable=False)  # 如 TS-001
    name = Column(String(200), nullable=False)
    description = Column(Text)
    project_id = Column(String(50))
    module = Column(String(100))
    user_id = Column(String(50), nullable=False, index=True)  # 所属用户ID
    test_type = Column(Enum(TestCaseType))  # 套件包含的测试类型
    
    # 执行配置
    environment = Column(String(100))  # 测试环境：dev/test/prod
    timeout = Column(Integer)  # 超时时间（秒）
    
    # 状态
    status = Column(Enum(Status), default=Status.DRAFT)
    
    # 软删除
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    
    # 元数据
    author = Column(String(100))
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now)
    
    # 关系定义
    test_cases = relationship("SuiteCaseRelation", back_populates="suite")
    runs = relationship("TestRunEntity", back_populates="suite")
    
    # 索引
    __table_args__ = (
        Index('ix_test_suites_project', 'project_id'),
        Index('ix_test_suites_is_deleted', 'is_deleted'),
    )
    
    def __repr__(self):
        return f"<TestSuiteEntity(suite_id={self.suite_id}, name={self.name})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "suite_id": self.suite_id,
            "name": self.name,
            "description": self.description,
            "project_id": self.project_id,
            "module": self.module,
            "user_id": self.user_id,
            "test_type": self.test_type.value if self.test_type else None,
            "environment": self.environment,
            "timeout": self.timeout,
            "status": self.status.value,
            "is_deleted": self.is_deleted,
            "author": self.author,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class SuiteCaseRelation(Base):
    """测试套件-用例关联实体"""
    __tablename__ = "suite_case_relations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    suite_id = Column(String(50), ForeignKey("test_suites.suite_id"), nullable=False)
    test_id = Column(String(50), ForeignKey("test_cases.test_id"), nullable=False)
    order = Column(Integer, default=0)  # 执行顺序
    user_id = Column(String(50), nullable=False, index=True)  # 所属用户ID
    
    # 关系定义
    suite = relationship("TestSuiteEntity", back_populates="test_cases")
    test_case = relationship("TestCaseEntity", back_populates="suites")
    
    # 唯一约束：同一套件中同一用例只能关联一次
    __table_args__ = (
        Index('ix_suite_case_unique', 'suite_id', 'test_id', unique=True),
    )
    
    def __repr__(self):
        return f"<SuiteCaseRelation(suite_id={self.suite_id}, test_id={self.test_id})>"


class TestRunEntity(Base):
    """测试运行实体"""
    __tablename__ = "test_runs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(50), unique=True, index=True, nullable=False)  # 如 TR-001
    suite_id = Column(String(50), ForeignKey("test_suites.suite_id"))
    project_id = Column(String(50), index=True)
    version_id = Column(String(50), index=True)   # 归属项目版本（迭代）
    user_id = Column(String(50), nullable=False, index=True)  # 所属用户ID
    environment = Column(String(100))
    status = Column(Enum(Status), default=Status.PENDING)
    
    # 统计信息
    total_cases = Column(Integer, default=0)
    passed_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    blocked_count = Column(Integer, default=0)
    
    # 执行时间
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    duration = Column(Float)  # 耗时（秒）
    
    # 元数据
    executor = Column(String(100))
    created_at = Column(DateTime, default=datetime.now)
    
    # 关系定义
    suite = relationship("TestSuiteEntity", back_populates="runs")
    executions = relationship("TestExecutionEntity", back_populates="test_run")
    
    # 索引
    __table_args__ = (
        Index('ix_test_runs_suite_id', 'suite_id'),
        Index('ix_test_runs_status', 'status'),
    )
    
    def __repr__(self):
        return f"<TestRunEntity(run_id={self.run_id}, status={self.status})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "run_id": self.run_id,
            "suite_id": self.suite_id,
            "project_id": self.project_id,
            "version_id": self.version_id,
            "user_id": self.user_id,
            "environment": self.environment,
            "status": self.status.value,
            "total_cases": self.total_cases,
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "blocked_count": self.blocked_count,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration": self.duration,
            "executor": self.executor,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class TestExecutionEntity(Base):
    """测试执行记录实体"""
    __tablename__ = "test_executions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    execution_id = Column(String(50), unique=True, index=True, nullable=False)
    test_id = Column(String(50), ForeignKey("test_cases.test_id"))
    run_id = Column(String(50), ForeignKey("test_runs.run_id"))
    user_id = Column(String(50), nullable=False, index=True)  # 所属用户ID
    
    # 执行结果
    status = Column(String(20), nullable=False)  # passed/failed/blocked
    actual_result = Column(Text)
    error_message = Column(Text)
    screenshot_path = Column(String(500))
    
    # 执行信息
    execution_time = Column(Float)  # 耗时（秒）
    executed_at = Column(DateTime, default=datetime.now)
    executor = Column(String(100))
    
    # 关系定义
    test_case = relationship("TestCaseEntity", back_populates="executions")
    test_run = relationship("TestRunEntity", back_populates="executions")
    
    # 索引
    __table_args__ = (
        Index('ix_test_executions_test_id', 'test_id'),
        Index('ix_test_executions_run_id', 'run_id'),
        Index('ix_test_executions_status', 'status'),
    )
    
    def __repr__(self):
        return f"<TestExecutionEntity(execution_id={self.execution_id}, status={self.status})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "execution_id": self.execution_id,
            "test_id": self.test_id,
            "run_id": self.run_id,
            "user_id": self.user_id,
            "status": self.status,
            "actual_result": self.actual_result,
            "error_message": self.error_message,
            "screenshot_path": self.screenshot_path,
            "execution_time": self.execution_time,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "executor": self.executor
        }


class TestCaseAuditEntity(Base):
    """测试用例审计日志实体"""
    __tablename__ = "test_case_audits"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50), ForeignKey("test_cases.test_id"))
    user_id = Column(String(50), nullable=False, index=True)  # 所属用户ID
    action = Column(String(20))  # create/update/delete/restore
    changed_fields = Column(JSON)  # 变更的字段和值
    changed_by = Column(String(100))
    changed_at = Column(DateTime, default=datetime.now)
    ip_address = Column(String(50))  # 操作IP
    
    # 关系定义
    test_case = relationship("TestCaseEntity", back_populates="audits")
    
    # 索引
    __table_args__ = (
        Index('ix_test_case_audits_test_id', 'test_id'),
        Index('ix_test_case_audits_action', 'action'),
        Index('ix_test_case_audits_changed_at', 'changed_at'),
    )
    
    def __repr__(self):
        return f"<TestCaseAuditEntity(test_id={self.test_id}, action={self.action})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "test_id": self.test_id,
            "user_id": self.user_id,
            "action": self.action,
            "changed_fields": self.changed_fields,
            "changed_by": self.changed_by,
            "changed_at": self.changed_at.isoformat() if self.changed_at else None,
            "ip_address": self.ip_address
        }


class TestCaseVersionEntity(Base):
    """测试用例版本快照 - 每次创建/更新/删除/回滚保存完整快照，支持按版本回滚"""
    __tablename__ = "test_case_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50), ForeignKey("test_cases.test_id"), nullable=False, index=True)
    user_id = Column(String(50), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    action = Column(String(20), nullable=False)  # create/update/delete/rollback
    snapshot = Column(JSON, nullable=False)
    changed_by = Column(String(100))
    changed_at = Column(DateTime, default=datetime.now)

    __table_args__ = (
        Index('ux_test_case_versions_test_version', 'test_id', 'version', unique=True),
    )

    def __repr__(self):
        return f"<TestCaseVersionEntity(test_id={self.test_id}, version={self.version})>"

    def to_dict(self, include_snapshot: bool = True):
        data = {
            "id": self.id,
            "test_id": self.test_id,
            "user_id": self.user_id,
            "version": self.version,
            "action": self.action,
            "changed_by": self.changed_by,
            "changed_at": self.changed_at.isoformat() if self.changed_at else None,
        }
        if include_snapshot:
            data["snapshot"] = self.snapshot
        return data


class TestCaseDraftEntity(Base):
    """测试用例草稿实体 - 存储临时编辑的测试用例，仅在点击"保存"后持久化到TestCaseEntity"""
    __tablename__ = "test_case_drafts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    draft_id = Column(String(50), unique=True, index=True, nullable=False)  # 如 DRAFT-001
    test_id = Column(String(50), nullable=True)  # 关联的测试用例ID（新建时为None）
    user_id = Column(String(50), nullable=False, index=True)  # 用户隔离
    draft_data = Column(JSON)  # 草稿数据（title, steps, expected_result等）
    status = Column(String(20), default="draft")  # draft / saved
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    __table_args__ = (
        # user_id 列已声明 index=True，会自动生成 ix_test_case_drafts_user_id，
        # 此处不可重复声明，否则 CREATE INDEX 执行两次并报 already exists
        Index('ix_test_case_drafts_test_id', 'test_id'),
        Index('ix_test_case_drafts_status', 'status'),
    )

    def __repr__(self):
        return f"<TestCaseDraftEntity(draft_id={self.draft_id}, status={self.status})>"

    def to_dict(self):
        return {
            "id": self.id,
            "draft_id": self.draft_id,
            "test_id": self.test_id,
            "user_id": self.user_id,
            "draft_data": self.draft_data,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class TestVerificationRecord(Base):
    """测试验证记录实体 - 记录3轮功能纠察的测试用例和执行结果"""
    __tablename__ = "test_verification_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_id = Column(String(50), unique=True, index=True, nullable=False)  # 如 VR-001
    round = Column(Integer, nullable=False)  # 测试轮次：1/2/3
    test_category = Column(String(50), nullable=False)  # 测试类别：login/database/cache/recall/constraint
    test_name = Column(String(200), nullable=False)  # 测试名称
    expected_result = Column(Text)  # 期望结果
    actual_result = Column(Text)  # 实际结果
    status = Column(String(20), nullable=False, default="pending")  # pass/fail/blocked/pending
    issues_found = Column(Text)  # 发现的问题
    fix_description = Column(Text)  # 修复方案
    executed_at = Column(DateTime)  # 执行时间
    user_id = Column(String(50), nullable=False)  # 用户隔离（索引在__table_args__中定义）
    created_at = Column(DateTime, default=datetime.now)

    __table_args__ = (
        Index('ix_test_verification_records_round', 'round'),
        Index('ix_test_verification_records_category', 'test_category'),
        Index('ix_test_verification_records_status', 'status'),
        Index('ix_test_verification_records_user_id', 'user_id'),
    )

    def __repr__(self):
        return f"<TestVerificationRecord(record_id={self.record_id}, round={self.round}, status={self.status})>"

    def to_dict(self):
        return {
            "id": self.id,
            "record_id": self.record_id,
            "round": self.round,
            "test_category": self.test_category,
            "test_name": self.test_name,
            "expected_result": self.expected_result,
            "actual_result": self.actual_result,
            "status": self.status,
            "issues_found": self.issues_found,
            "fix_description": self.fix_description,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


# 导出所有实体
__all__ = [
    "TestCaseEntity",
    "TestSuiteEntity",
    "SuiteCaseRelation",
    "TestRunEntity",
    "TestExecutionEntity",
    "TestCaseAuditEntity",
    "TestCaseVersionEntity",
    "TestCaseDraftEntity",
    "TestVerificationRecord"
]