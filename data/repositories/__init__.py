"""
数据仓储模块
提供数据访问层的统一接口
"""

from .base import (
    BaseRepository,
    FilterCondition,
    PageResult,
    VectorRepositoryMixin
)

from data.entities.requirement_entity import RequirementModel
from data.entities.bug_entity import BugModel

from .requirement_repository import (
    RequirementRepository
)

from .testcase_repository import (
    TestCaseModel,
    TestCaseRepository,
    TestSuiteRepository,
    TestRunRepository,
    TestExecutionRepository
)

from .bug_repository import (
    BugRepository
)

__all__ = [
    # 基类
    "BaseRepository",
    "FilterCondition",
    "PageResult",
    "VectorRepositoryMixin",
    
    # 需求
    "RequirementModel",
    "RequirementRepository",
    
    # 测试用例
    "TestCaseModel",
    "TestCaseRepository",
    "TestSuiteRepository",
    "TestRunRepository",
    "TestExecutionRepository",
    
    # BUG
    "BugModel",
    "BugRepository"
]