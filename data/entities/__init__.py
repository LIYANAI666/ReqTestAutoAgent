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
]