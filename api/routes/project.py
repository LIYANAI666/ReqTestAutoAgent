"""
项目API路由
提供项目的CRUD操作
"""
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import OperationalError

from api.deps import get_db
from api.dependencies import get_current_user_id, get_current_user
from data.database import safe_commit
from data.entities.project_entity import ProjectEntity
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