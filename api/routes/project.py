"""
项目API路由
提供项目的CRUD操作
"""
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.exc import OperationalError

from api.deps import get_db
from api.dependencies import get_current_user_id, get_current_user
from data.database import safe_commit
from data.entities.project_entity import ProjectEntity
from data.entities.requirement_entity import RequirementModel
from data.entities.testcase_entity import TestCaseEntity
from data.repositories.project_repository import ProjectRepository
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/projects", tags=["项目"])


class ProjectCreateRequest(BaseModel):
    """创建项目请求"""
    name: str = Field(..., description="项目名称", min_length=1, max_length=200)
    description: Optional[str] = Field(None, description="项目描述")
    project_id: Optional[str] = Field(None, description="自定义项目ID，不提供则自动生成")

    model_config = ConfigDict(extra="allow")


class ProjectResponse(BaseModel):
    """项目响应"""
    id: int
    project_id: str
    name: str
    description: Optional[str] = None
    user_id: str
    status: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ProjectListResponse(BaseModel):
    """项目列表响应"""
    total: int
    items: List[ProjectResponse]


class ProjectUpdateRequest(BaseModel):
    """项目更新请求（字段为空表示不修改）"""
    name: Optional[str] = Field(None, description="项目名称", min_length=1, max_length=200)
    description: Optional[str] = Field(None, description="项目描述")
    status: Optional[str] = Field(None, description="项目状态：active / archived")


class ProjectStatsItem(BaseModel):
    """单个项目的聚合统计"""
    project_id: str
    name: str
    description: Optional[str] = None
    status: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    requirement_count: int = 0
    testcase_count: int = 0
    last_activity_at: Optional[str] = None
    # 当前阶段：awaiting_requirement / awaiting_cases / cases_ready
    stage: str
    # 数据模型暂未按项目归属脑图，保留字段并恒为 None，避免前端伪造状态
    mindmap_status: Optional[str] = None


class ProjectStatsResponse(BaseModel):
    """项目统计列表响应"""
    total: int
    items: List[ProjectStatsItem]


class ProjectDeleteResponse(BaseModel):
    """删除项目响应"""
    success: bool
    project_id: str
    message: str


@router.post("", response_model=ProjectResponse)
async def create_project(
    req: ProjectCreateRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session=Depends(get_db)
):
    """
    创建新项目
    
    Args:
        req: 项目创建请求
        user_id: 当前用户ID
    
    Returns:
        创建的项目信息
    """
    repo = ProjectRepository(session)
    
    # 生成项目ID
    import uuid
    project_id = req.project_id or f"PRJ-{uuid.uuid4().hex[:8].upper()}"
    
    # 检查是否已存在
    existing = repo.find_by_project_id(project_id)
    if existing:
        raise HTTPException(status_code=409, detail=f"项目ID {project_id} 已存在")
    
    project = ProjectEntity(
        project_id=project_id,
        name=req.name,
        description=req.description,
        user_id=user_id,
        status="active"
    )
    
    # 带重试的创建（兼容SQLite并发写入）
    import time as _time
    max_retries = 5
    last_error = None
    for attempt in range(max_retries):
        try:
            project = repo.create(project)
            safe_commit(session)
            break
        except OperationalError as e:
            session.rollback()
            if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                logger.warning(f"创建项目写入冲突，重试 {attempt + 1}/{max_retries}")
                _time.sleep(0.2 * (attempt + 1))
                last_error = e
                continue
            raise
        except HTTPException:
            raise
        except Exception as e:
            session.rollback()
            raise
    else:
        if last_error:
            raise last_error
        raise RuntimeError("创建项目失败，已达到最大重试次数")
    
    logger.info(f"项目创建成功: {project_id} by user {user_id}")
    
    return ProjectResponse(
        id=project.id,
        project_id=project.project_id,
        name=project.name,
        description=project.description,
        user_id=project.user_id,
        status=project.status,
        created_at=project.created_at.isoformat() if project.created_at else None,
        updated_at=project.updated_at.isoformat() if project.updated_at else None
    )


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session=Depends(get_db)
):
    """
    获取当前用户的所有项目
    
    Args:
        user_id: 当前用户ID
    
    Returns:
        项目列表
    """
    repo = ProjectRepository(session)
    projects = repo.find_by_user(user_id)
    
    items = [
        ProjectResponse(
            id=p.id,
            project_id=p.project_id,
            name=p.name,
            description=p.description,
            user_id=p.user_id,
            status=p.status,
            created_at=p.created_at.isoformat() if p.created_at else None,
            updated_at=p.updated_at.isoformat() if p.updated_at else None
        )
        for p in projects
    ]
    
    return ProjectListResponse(total=len(items), items=items)


def _serialize_project(project: ProjectEntity) -> ProjectResponse:
    """项目实体转响应模型"""
    return ProjectResponse(
        id=project.id,
        project_id=project.project_id,
        name=project.name,
        description=project.description,
        user_id=project.user_id,
        status=project.status,
        created_at=project.created_at.isoformat() if project.created_at else None,
        updated_at=project.updated_at.isoformat() if project.updated_at else None
    )


@router.get("/stats", response_model=ProjectStatsResponse)
async def get_project_stats(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session=Depends(get_db)
):
    """
    获取当前用户各项目的聚合统计

    统计口径：
    - requirement_count：requirements 表中归属该项目的需求数量
    - testcase_count：test_cases 表中未删除、归属该项目的用例数量
    - last_activity_at：需求与用例最后更新时间的较大值
    - stage：由统计结果推导，无需求 → awaiting_requirement；有需求无用例 → awaiting_cases；否则 cases_ready
    - mindmap_status：当前数据模型的思维导图未按项目归档，固定返回 None，避免前端伪造状态
    """
    projects = ProjectRepository(session).find_by_user(user_id)

    requirement_rows = session.query(
        RequirementModel.project_id,
        func.count(RequirementModel.id),
        func.max(RequirementModel.updated_at)
    ).filter(
        RequirementModel.user_id == user_id,
        RequirementModel.project_id.isnot(None)
    ).group_by(RequirementModel.project_id).all()

    requirement_map = {
        row[0]: {"count": int(row[1] or 0), "last": row[2]}
        for row in requirement_rows
        if row[0]
    }

    case_rows = session.query(
        TestCaseEntity.project_id,
        func.count(TestCaseEntity.id),
        func.max(TestCaseEntity.updated_at)
    ).filter(
        TestCaseEntity.user_id == user_id,
        TestCaseEntity.is_deleted == False,  # noqa: E712 - SQLAlchemy 需要 == 比较
        TestCaseEntity.project_id.isnot(None)
    ).group_by(TestCaseEntity.project_id).all()

    case_map = {
        row[0]: {"count": int(row[1] or 0), "last": row[2]}
        for row in case_rows
        if row[0]
    }

    items: List[ProjectStatsItem] = []
    for project in projects:
        requirement = requirement_map.get(project.project_id, {"count": 0, "last": None})
        testcase = case_map.get(project.project_id, {"count": 0, "last": None})

        timestamps = [value for value in (requirement["last"], testcase["last"]) if value]
        last_activity = max(timestamps) if timestamps else None

        if requirement["count"] == 0:
            stage = "awaiting_requirement"
        elif testcase["count"] == 0:
            stage = "awaiting_cases"
        else:
            stage = "cases_ready"

        items.append(ProjectStatsItem(
            project_id=project.project_id,
            name=project.name,
            description=project.description,
            status=project.status,
            created_at=project.created_at.isoformat() if project.created_at else None,
            updated_at=project.updated_at.isoformat() if project.updated_at else None,
            requirement_count=requirement["count"],
            testcase_count=testcase["count"],
            last_activity_at=last_activity.isoformat() if last_activity else None,
            stage=stage,
            mindmap_status=None
        ))

    return ProjectStatsResponse(total=len(items), items=items)


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    req: ProjectUpdateRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session=Depends(get_db)
):
    """
    更新项目基础信息

    仅允许修改名称、描述与状态，字段为 None 表示保持原值。
    """
    repo = ProjectRepository(session)
    project = repo.find_by_project_id(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权修改该项目")

    if req.name is not None:
        name = req.name.strip()
        if not name:
            raise HTTPException(status_code=422, detail="项目名称不能为空")
        project.name = name
    if req.description is not None:
        project.description = req.description
    if req.status is not None:
        allowed_status = {"active", "archived", "completed", "draft"}
        if req.status not in allowed_status:
            raise HTTPException(status_code=422, detail=f"不支持的项目状态: {req.status}")
        project.status = req.status

    repo.update(project)
    safe_commit(session)

    logger.info(f"项目更新成功: {project_id} by user {user_id}")
    return _serialize_project(project)


@router.delete("/{project_id}", response_model=ProjectDeleteResponse)
async def delete_project(
    project_id: str,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session=Depends(get_db)
):
    """
    删除项目

    只删除项目记录本身，关联的需求与测试用例数据保留，避免误删资产。
    """
    repo = ProjectRepository(session)
    project = repo.find_by_project_id(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权删除该项目")

    repo.delete(project.id)
    safe_commit(session)

    logger.info(f"项目删除成功: {project_id} by user {user_id}")
    return ProjectDeleteResponse(
        success=True,
        project_id=project_id,
        message="项目已删除，关联的需求与用例数据保留"
    )


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session=Depends(get_db)
):
    """
    获取项目详情
    
    Args:
        project_id: 项目ID
        user_id: 当前用户ID
    
    Returns:
        项目信息
    """
    repo = ProjectRepository(session)
    project = repo.find_by_project_id(project_id)
    
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权访问该项目")
    
    return ProjectResponse(
        id=project.id,
        project_id=project.project_id,
        name=project.name,
        description=project.description,
        user_id=project.user_id,
        status=project.status,
        created_at=project.created_at.isoformat() if project.created_at else None,
        updated_at=project.updated_at.isoformat() if project.updated_at else None
    )