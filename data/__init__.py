"""
数据层模块
提供数据持久化和访问功能
"""

from .database import (
    Base,
    Database,
    DatabaseConfig,
    get_database,
    get_session,
    session_scope,
    safe_commit
)

from .unit_of_work import (
    UnitOfWork,
    Repositories,
    unit_of_work,
    transactional,
    RepositoryFactory
)

from .repositories import (
    BaseRepository,
    FilterCondition,
    PageResult,
    VectorRepositoryMixin,
    RequirementModel,
    RequirementRepository,
    TestCaseModel,
    TestCaseRepository,
    BugModel,
    BugRepository
)

__all__ = [
    # 数据库
    "Base",
    "Database",
    "DatabaseConfig",
    "get_database",
    "get_session",
    "session_scope",
    
    # 工作单元
    "UnitOfWork",
    "Repositories",
    "unit_of_work",
    "transactional",
    "RepositoryFactory",
    
    # 仓储
    "BaseRepository",
    "FilterCondition",
    "PageResult",
    "VectorRepositoryMixin",
    "RequirementModel",
    "RequirementRepository",
    "TestCaseModel",
    "TestCaseRepository",
    "BugModel",
    "BugRepository"
]