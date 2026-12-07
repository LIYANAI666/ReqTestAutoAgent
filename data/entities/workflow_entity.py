"""
线性工作流数据实体

对应"上传原型图/需求文档 → 测试点思维导图 → 主/子功能划分 → 测试用例生成"的持久化存储。
与旧的三次迭代(deep_analysis)流程解耦，独立建表。
"""
from typing import Any, Dict
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Boolean

from data.database import Base


class WorkflowAnalysisEntity(Base):
    """工作流分析记录（上传源 + 原始测试点梳理结果）"""
    __tablename__ = "workflow_analyses"

    id = Column(String(36), primary_key=True, index=True)
    analysis_id = Column(String(50), unique=True, index=True, nullable=False)
    user_id = Column(String(50), nullable=False, index=True)

    source_type = Column(String(20))  # image / document / text
    source_name = Column(String(500))
    project_id = Column(String(50), index=True)      # 归属项目（上传时传入）
    version_id = Column(String(50), index=True)      # 归属项目版本（迭代）
    requirement_id = Column(String(50), index=True)  # 归属需求（上传时传入）
    summary = Column(Text)  # 文档/图片摘要
    requirement_analysis = Column(JSON)  # 结构化需求事实（业务规则/页面/交互/约束）
    function_hierarchy = Column(JSON)     # 确认版脑图推导的功能层级
    test_points_data = Column(JSON)  # 测试点梳理结果

    status = Column(String(30), default="analyzed")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "analysis_id": self.analysis_id,
            "user_id": self.user_id,
            "source_type": self.source_type,
            "source_name": self.source_name,
            "project_id": self.project_id,
            "version_id": self.version_id,
            "requirement_id": self.requirement_id,
            "summary": self.summary,
            "requirement_analysis": self.requirement_analysis,
            "function_hierarchy": self.function_hierarchy,
            "test_points_data": self.test_points_data,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class WorkflowMindMapEntity(Base):
    """工作流思维导图（主功能 → 子功能 → 测试点 树形结构）"""
    __tablename__ = "workflow_mind_maps"

    id = Column(String(36), primary_key=True, index=True)
    map_id = Column(String(50), unique=True, index=True, nullable=False)
    analysis_id = Column(String(50), index=True, nullable=False)
    user_id = Column(String(50), nullable=False, index=True)

    title = Column(String(500))
    map_data = Column(JSON)  # 完整导图 JSON（含 root_node）
    total_nodes = Column(Integer, default=0)
    # 版本追溯：当前生效版本，具体快照见 mindmap_versions 表
    current_version_id = Column(String(50), index=True)
    version_no = Column(Integer, default=1)

    # 一致性：上游需求分析被人工修改后，脑图需要重新同步
    needs_sync = Column(Boolean, default=False, index=True)
    sync_reason = Column(String(500))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "map_id": self.map_id,
            "analysis_id": self.analysis_id,
            "user_id": self.user_id,
            "title": self.title,
            "map_data": self.map_data,
            "total_nodes": self.total_nodes,
            "current_version_id": self.current_version_id,
            "version_no": self.version_no,
            "needs_sync": bool(self.needs_sync),
            "sync_reason": self.sync_reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class WorkflowTestCaseEntity(Base):
    """工作流测试用例（表格字段：编号/主功能/子功能/优先级/标题/预设条件/步骤/预期结果/测试结果）"""
    __tablename__ = "workflow_test_cases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_no = Column(String(50), index=True, nullable=False)  # 用例编号（analysis 内唯一）
    analysis_id = Column(String(50), index=True, nullable=False)
    user_id = Column(String(50), nullable=False, index=True)

    main_function = Column(String(200))  # 主功能
    sub_function = Column(String(200))   # 子功能
    priority = Column(String(10))        # 优先级
    title = Column(Text)                 # 用例标题
    preconditions = Column(Text)         # 用例预设条件
    steps = Column(JSON)                 # 测试用例步骤（字符串数组）
    expected_result = Column(Text)       # 预期结果
    test_result = Column(String(50), default="未执行")  # 测试结果

    # 测试点追溯：用例 -> 测试点 -> 脑图版本
    test_point_id = Column(String(100), index=True)      # 来源测试点稳定ID
    mindmap_version_id = Column(String(50), index=True)  # 生成该用例时的脑图版本
    source_refs = Column(JSON)                           # 来源引用（文档页/图片区域/节点路径）
    generation_task_id = Column(String(50), index=True)  # 所属分批生成任务

    # 生命周期（P4）
    needs_review = Column(Boolean, default=False, index=True)  # 脑图变更后需复核
    is_deleted = Column(Boolean, default=False, index=True)    # 软删除
    deleted_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "case_no": self.case_no,
            "analysis_id": self.analysis_id,
            "main_function": self.main_function,
            "sub_function": self.sub_function,
            "priority": self.priority,
            "title": self.title,
            "preconditions": self.preconditions,
            "steps": self.steps,
            "expected_result": self.expected_result,
            "test_result": self.test_result,
            "test_point_id": self.test_point_id,
            "mindmap_version_id": self.mindmap_version_id,
            "source_refs": self.source_refs,
            "generation_task_id": self.generation_task_id,
            "needs_review": bool(self.needs_review),
            "is_deleted": bool(self.is_deleted),
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


__all__ = [
    "WorkflowAnalysisEntity",
    "WorkflowMindMapEntity",
    "WorkflowTestCaseEntity",
]