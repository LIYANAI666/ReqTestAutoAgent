"""
BUG数据模型
定义BUG的数据结构
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from .base import (
    BaseDocument, IDMixin, TimestampMixin,
    BugStatus, BugSeverity, Priority
)


class BugBase(BaseDocument):
    """BUG基础模型"""
    bug_id: str = Field(..., description="BUG ID，如BUG-001")
    title: str = Field(..., description="BUG标题")
    description: Optional[str] = Field(None, description="BUG描述")
    project_id: Optional[str] = Field(None, description="所属项目ID")
    module: Optional[str] = Field(None, description="所属模块")
    severity: BugSeverity = Field(default=BugSeverity.MAJOR, description="严重程度")
    priority: Priority = Field(default=Priority.P1, description="优先级")
    status: BugStatus = Field(default=BugStatus.NEW, description="BUG状态")
    
    model_config = ConfigDict(use_enum_values=True)


class BugCreate(BugBase):
    """创建BUG模型"""
    pass


class Bug(BugBase, IDMixin, TimestampMixin):
    """BUG完整模型（数据库模型）"""
    
    # 详细信息
    reproduction_steps: List[str] = Field(
        default_factory=list,
        description="复现步骤"
    )
    expected_behavior: Optional[str] = Field(None, description="预期行为")
    actual_behavior: Optional[str] = Field(None, description="实际行为")
    
    # 环境信息
    environment: Dict[str, Any] = Field(
        default_factory=dict,
        description="环境信息，如操作系统、浏览器等"
    )
    
    # 关联信息
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    test_case_id: Optional[str] = Field(None, description="关联测试用例ID")
    related_bug_ids: List[str] = Field(
        default_factory=list,
        description="关联BUG ID列表"
    )
    
    # 向量信息
    vector: Optional[List[float]] = Field(None, description="BUG向量表示")
    
    # 分类信息
    bug_type: Optional[str] = Field(None, description="BUG类型，如功能缺陷、性能问题等")
    root_cause: Optional[str] = Field(None, description="根本原因")
    impact_scope: Optional[str] = Field(None, description="影响范围")
    
    # 修复信息
    fix_version: Optional[str] = Field(None, description="修复版本")
    fix_description: Optional[str] = Field(None, description="修复描述")
    fixed_at: Optional[datetime] = Field(None, description="修复时间")
    
    # 人员信息
    reporter: Optional[str] = Field(None, description="报告人")
    assignee: Optional[str] = Field(None, description="指派人")
    verifier: Optional[str] = Field(None, description="验证人")
    
    # 时间信息
    confirmed_at: Optional[datetime] = Field(None, description="确认时间")
    verified_at: Optional[datetime] = Field(None, description="验证时间")
    closed_at: Optional[datetime] = Field(None, description="关闭时间")
    
    # 元数据
    tags: List[str] = Field(default_factory=list, description="标签列表")
    attachments: List[str] = Field(
        default_factory=list,
        description="附件列表"
    )
    
    model_config = ConfigDict(use_enum_values=True)


class BugUpdate(BaseModel):
    """BUG更新模型"""
    title: Optional[str] = None
    description: Optional[str] = None
    severity: Optional[BugSeverity] = None
    priority: Optional[Priority] = None
    status: Optional[BugStatus] = None
    reproduction_steps: Optional[List[str]] = None
    assignee: Optional[str] = None
    tags: Optional[List[str]] = None
    
    model_config = ConfigDict(use_enum_values=True)


class BugInDB(Bug):
    """数据库中的BUG模型"""
    pass


class BugSummary(BaseModel):
    """BUG摘要模型（用于列表展示）"""
    id: int
    bug_id: str
    title: str
    module: Optional[str]
    severity: BugSeverity
    priority: Priority
    status: BugStatus
    reporter: Optional[str]
    created_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True
    )


class BugSearchRequest(BaseModel):
    """BUG搜索请求模型"""
    query: str = Field(..., description="搜索关键词")
    top_k: int = Field(default=10, description="返回数量")
    threshold: float = Field(default=0.7, description="相似度阈值")
    filters: Optional[Dict[str, Any]] = Field(None, description="过滤条件")
    
    model_config = ConfigDict(use_enum_values=True)


class BugSearchResult(BaseModel):
    """BUG搜索结果模型"""
    query: str
    bugs: List[Bug]
    scores: List[float] = Field(
        default_factory=list,
        description="相似度分数列表"
    )
    total_count: int = Field(..., description="匹配总数")
    search_time: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)


class BugAnalysisResult(BaseModel):
    """BUG分析结果模型"""
    bug_id: str
    bug_type: str = Field(..., description="BUG类型")
    root_cause: str = Field(..., description="根本原因")
    impact_scope: str = Field(..., description="影响范围")
    prevention_measures: List[str] = Field(
        default_factory=list,
        description="预防措施"
    )
    related_test_scenarios: List[str] = Field(
        default_factory=list,
        description="相关测试场景"
    )
    analysis_time: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)


class BugVectorizationResult(BaseModel):
    """BUG向量化结果模型"""
    bug_id: str
    vector: List[float]
    vector_dimension: int = Field(..., description="向量维度")
    vectorization_time: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)