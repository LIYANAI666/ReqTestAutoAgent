"""数据实体包 - 确保所有实体被SQLAlchemy Base.metadata注册"""
from data.entities.user_entity import UserEntity, LoginLogEntity
from data.entities.project_entity import ProjectEntity
from data.entities.testcase_entity import (
    TestCaseEntity,
    TestSuiteEntity,
    SuiteCaseRelation,
    TestRunEntity,
    TestExecutionEntity,
    TestCaseAuditEntity,
)
from data.entities.requirement_entity import RequirementModel
from data.entities.bug_entity import BugModel
from data.entities.deep_analysis_entity import (
    DeepAnalysisEntity,
    MindMapEntity,
    IterationRecordEntity,
)
from data.entities.workflow_entity import (
    WorkflowAnalysisEntity,
    WorkflowMindMapEntity,
    WorkflowTestCaseEntity,
)
from data.entities.mindmap_version_entity import MindMapVersionEntity
from data.entities.llm_provider_entity import LLMProviderConfigEntity, LLMTaskModelEntity
from data.entities.notification_entity import NotificationEntity
from data.entities.version_entity import ProjectVersionEntity, VersionAssetEntity
from data.entities.automation_entity import AutomationCaseEntity

__all__ = [
    "UserEntity",
    "LoginLogEntity",
    "ProjectEntity",
    "TestCaseEntity",
    "TestSuiteEntity",
    "SuiteCaseRelation",
    "TestRunEntity",
    "TestExecutionEntity",
    "TestCaseAuditEntity",
    "RequirementModel",
    "BugModel",
    "DeepAnalysisEntity",
    "MindMapEntity",
    "IterationRecordEntity",
    "WorkflowAnalysisEntity",
    "WorkflowMindMapEntity",
    "WorkflowTestCaseEntity",
    "MindMapVersionEntity",
    "LLMProviderConfigEntity",
    "LLMTaskModelEntity",
    "NotificationEntity",
    "ProjectVersionEntity",
    "VersionAssetEntity",
    "AutomationCaseEntity",
]