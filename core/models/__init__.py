"""
数据模型模块
导出所有数据模型和枚举类型
"""

# 基础模型和枚举
from .base import (
    # 枚举类型
    Priority,
    Status,
    RequirementStatus,
    TestCaseStatus,
    BugStatus,
    BugSeverity,
    TestMethod,
    TestCaseType,
    FileType,
    
    # 基础模型
    BaseDocument,
    TimestampMixin,
    IDMixin,
    
    # 嵌套模型
    InputField,
    OutputField,
    TestStep,
    FunctionPoint,
    RequirementChange,
)

# 需求模型
from .requirement import (
    RequirementBase,
    RequirementCreate,
    Requirement,
    RequirementUpdate,
    RequirementInDB,
    RequirementSummary,
    RequirementAnalysisResult,
)

# 测试用例模型
from .testcase import (
    TestCaseBase,
    TestCaseCreate,
    TestCase,
    TestCaseUpdate,
    TestCaseInDB,
    TestCaseSummary,
    TestCaseGenerationRequest,
    TestCaseGenerationResult,
    TestCaseExecutionResult,
)

# BUG模型
from .bug import (
    BugBase,
    BugCreate,
    Bug,
    BugUpdate,
    BugInDB,
    BugSummary,
    BugSearchRequest,
    BugSearchResult,
    BugAnalysisResult,
    BugVectorizationResult,
)

# 项目模型
from .project import (
    ProjectBase,
    ProjectCreate,
    Project,
    ProjectUpdate,
    ProjectInDB,
    ProjectSummary,
    ProjectStatistics,
)

# UI测试模型
from .ui_test import (
    BrowserType,
    ElementLocatorType,
    UIComponentType,
    UIActionType,
    UIAction,
    UIElement,
    UIPage,
    UITestStep,
    UITestCase,
    UITestSuite,
    UIComponentMapping,
    PlaywrightCodeConfig,
    STANDARD_COMPONENT_MAPPINGS,
)

__all__ = [
    # 枚举类型
    "Priority",
    "Status",
    "RequirementStatus",
    "TestCaseStatus",
    "BugStatus",
    "BugSeverity",
    "TestMethod",
    "TestCaseType",
    "FileType",
    
    # 基础模型
    "BaseDocument",
    "TimestampMixin",
    "IDMixin",
    
    # 嵌套模型
    "InputField",
    "OutputField",
    "TestStep",
    "FunctionPoint",
    "RequirementChange",
    
    # 需求模型
    "RequirementBase",
    "RequirementCreate",
    "Requirement",
    "RequirementUpdate",
    "RequirementInDB",
    "RequirementSummary",
    "RequirementAnalysisResult",
    
    # 测试用例模型
    "TestCaseBase",
    "TestCaseCreate",
    "TestCase",
    "TestCaseUpdate",
    "TestCaseInDB",
    "TestCaseSummary",
    "TestCaseGenerationRequest",
    "TestCaseGenerationResult",
    "TestCaseExecutionResult",
    
    # BUG模型
    "BugBase",
    "BugCreate",
    "Bug",
    "BugUpdate",
    "BugInDB",
    "BugSummary",
    "BugSearchRequest",
    "BugSearchResult",
    "BugAnalysisResult",
    "BugVectorizationResult",
    
    # 项目模型
    "ProjectBase",
    "ProjectCreate",
    "Project",
    "ProjectUpdate",
    "ProjectInDB",
    "ProjectSummary",
    "ProjectStatistics",
    
    # UI测试模型
    "BrowserType",
    "ElementLocatorType",
    "UIComponentType",
    "UIActionType",
    "UIAction",
    "UIElement",
    "UIPage",
    "UITestStep",
    "UITestCase",
    "UITestSuite",
    "UIComponentMapping",
    "PlaywrightCodeConfig",
    "STANDARD_COMPONENT_MAPPINGS",
]
