"""
Alembic migration environment configuration
"""
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Enum, Boolean, JSON, Float, ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Create a separate Base for migrations to avoid dependency issues
Base = declarative_base()

# Define simplified enum types for migration
TestCaseType = Enum("UI测试", "接口测试", "单元测试", "集成测试", "系统测试", 
                   "端到端测试", "回归测试", "性能测试", "安全测试", 
                   "兼容性测试", "冒烟测试", "可用性测试", "探索性测试", name="testcasetype")
TestMethod = Enum("等价类划分", "边界值分析", "因果图", "错误推测", "场景法", 
                  "正交试验", "判定表", "状态转换", name="testmethod")
Priority = Enum("P0", "P1", "P2", "P3", name="priority")
TestCaseStatus = Enum("草稿", "待评审", "已评审", "已执行", "阻塞", name="testcasestatus")
Status = Enum("草稿", "待执行", "执行中", "已完成", "阻塞", name="status")

# Get enum values for defaults
TEST_CASE_STATUS_DRAFT = "草稿"
STATUS_DRAFT = "草稿"
STATUS_PENDING = "待执行"


class TestCaseEntity(Base):
    __tablename__ = "test_cases"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    test_type = Column(TestCaseType, nullable=False)
    test_method = Column(TestMethod, nullable=False)
    requirement_id = Column(String(50))
    project_id = Column(String(50))
    module = Column(String(100))
    priority = Column(Priority, nullable=False)
    status = Column(TestCaseStatus, nullable=False)
    preconditions = Column(JSON)
    steps = Column(JSON)
    postconditions = Column(JSON)
    test_data = Column(JSON)
    expected_result = Column(Text)
    is_automated = Column(Boolean, default=False)
    automation_code = Column(Text)
    author = Column(String(100))
    reviewer = Column(String(100))
    tags = Column(JSON)
    needs_update = Column(Boolean, default=False)
    update_reason = Column(String(500))
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now)
    
    __table_args__ = (
        Index('ix_test_cases_project_test_id', 'project_id', 'test_id'),
        Index('ix_test_cases_priority', 'priority'),
        Index('ix_test_cases_status', 'status'),
        Index('ix_test_cases_test_type', 'test_type'),
        Index('ix_test_cases_is_deleted', 'is_deleted'),
    )


class TestSuiteEntity(Base):
    __tablename__ = "test_suites"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    suite_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    project_id = Column(String(50))
    module = Column(String(100))
    test_type = Column(TestCaseType)
    environment = Column(String(100))
    timeout = Column(Integer)
    status = Column(Status, default=STATUS_DRAFT)
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    author = Column(String(100))
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now)
    
    __table_args__ = (
        Index('ix_test_suites_project', 'project_id'),
        Index('ix_test_suites_is_deleted', 'is_deleted'),
    )


class SuiteCaseRelation(Base):
    __tablename__ = "suite_case_relations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    suite_id = Column(String(50), nullable=False)
    test_id = Column(String(50), nullable=False)
    order = Column(Integer, default=0)
    
    __table_args__ = (
        Index('ix_suite_case_unique', 'suite_id', 'test_id', unique=True),
    )


class TestRunEntity(Base):
    __tablename__ = "test_runs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(50), unique=True, index=True, nullable=False)
    suite_id = Column(String(50))
    environment = Column(String(100))
    status = Column(Status, default=STATUS_PENDING)
    total_cases = Column(Integer, default=0)
    passed_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    blocked_count = Column(Integer, default=0)
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    duration = Column(Float)
    executor = Column(String(100))
    created_at = Column(DateTime, default=datetime.now)
    
    __table_args__ = (
        Index('ix_test_runs_suite_id', 'suite_id'),
        Index('ix_test_runs_status', 'status'),
    )


class TestExecutionEntity(Base):
    __tablename__ = "test_executions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    execution_id = Column(String(50), unique=True, index=True, nullable=False)
    test_id = Column(String(50))
    run_id = Column(String(50))
    status = Column(String(20), nullable=False)
    actual_result = Column(Text)
    error_message = Column(Text)
    screenshot_path = Column(String(500))
    execution_time = Column(Float)
    executed_at = Column(DateTime, default=datetime.now)
    executor = Column(String(100))
    
    __table_args__ = (
        Index('ix_test_executions_test_id', 'test_id'),
        Index('ix_test_executions_run_id', 'run_id'),
        Index('ix_test_executions_status', 'status'),
    )


class TestCaseAuditEntity(Base):
    __tablename__ = "test_case_audits"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50))
    action = Column(String(20))
    changed_fields = Column(JSON)
    changed_by = Column(String(100))
    changed_at = Column(DateTime, default=datetime.now)
    ip_address = Column(String(50))
    
    __table_args__ = (
        Index('ix_test_case_audits_test_id', 'test_id'),
        Index('ix_test_case_audits_action', 'action'),
        Index('ix_test_case_audits_changed_at', 'changed_at'),
    )


target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()