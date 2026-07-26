"""
项目数据模型
定义项目的数据结构
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from .base import (
    BaseDocument, IDMixin, TimestampMixin,
    Status
)


class ProjectBase(BaseDocument):
    """项目基础模型"""
    project_id: str = Field(..., description="项目ID，如PROJ-001")
    name: str = Field(..., description="项目名称")
    description: Optional[str] = Field(None, description="项目描述")
    status: Status = Field(default=Status.IN_PROGRESS, description="项目状态")
    
    model_config = ConfigDict(use_enum_values=True)


class ProjectCreate(ProjectBase):
    """创建项目模型"""
    pass


class Project(ProjectBase, IDMixin, TimestampMixin):
    """项目完整模型（数据库模型）"""
    
    # 基本信息
    code: Optional[str] = Field(None, description="项目代码")
    version: str = Field(default="1.0.0", description="项目版本")
    
    # 统计信息
    requirement_count: int = Field(default=0, description="需求数量")
    testcase_count: int = Field(default=0, description="用例数量")
    bug_count: int = Field(default=0, description="BUG数量")
    
    # 配置信息
    config: Dict[str, Any] = Field(
        default_factory=dict,
        description="项目配置"
    )
    
    # 人员信息
    owner: Optional[str] = Field(None, description="项目负责人")
    members: List[str] = Field(
        default_factory=list,
        description="项目成员列表"
    )
    
    # 时间信息
    start_date: Optional[datetime] = Field(None, description="开始日期")
    end_date: Optional[datetime] = Field(None, description="结束日期")
    
    # 元数据
    tags: List[str] = Field(default_factory=list, description="标签列表")
    
    model_config = ConfigDict(use_enum_values=True)


class ProjectUpdate(BaseModel):
    """项目更新模型"""
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[Status] = None
    owner: Optional[str] = None
    members: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    
    model_config = ConfigDict(use_enum_values=True)


class ProjectInDB(Project):
    """数据库中的项目模型"""
    pass


class ProjectSummary(BaseModel):
    """项目摘要模型（用于列表展示）"""
    id: int
    project_id: str
    name: str
    status: Status
    requirement_count: int
    testcase_count: int
    bug_count: int
    owner: Optional[str]
    created_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True
    )


class ProjectStatistics(BaseModel):
    """项目统计模型"""
    project_id: str
    total_requirements: int = Field(..., description="总需求数")
    total_testcases: int = Field(..., description="总用例数")
    total_bugs: int = Field(..., description="总BUG数")
    
    # 用例统计
    automated_testcases: int = Field(default=0, description="自动化用例数")
    manual_testcases: int = Field(default=0, description="手动用例数")
    passed_testcases: int = Field(default=0, description="通过用例数")
    failed_testcases: int = Field(default=0, description="失败用例数")
    
    # BUG统计
    open_bugs: int = Field(default=0, description="未关闭BUG数")
    closed_bugs: int = Field(default=0, description="已关闭BUG数")
    blocker_bugs: int = Field(default=0, description="阻塞级BUG数")
    critical_bugs: int = Field(default=0, description="严重级BUG数")
    
    # 覆盖率
    requirement_coverage: float = Field(default=0.0, description="需求覆盖率")
    testcase_coverage: float = Field(default=0.0, description="用例覆盖率")
    
    statistics_time: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)