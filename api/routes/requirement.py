"""
需求API路由
提供需求相关的RESTful接口
"""
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query

from api.models import (
    RequirementCreateRequest,
    RequirementParseRequest,
    RequirementUpdateRequest,
    RequirementResponse,
    RequirementListResponse,
    BaseResponse
)
from api.deps import get_db, get_req_service, PaginationParams
from api.dependencies import get_current_user_id
from data import RequirementModel
from data.database import safe_commit
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/requirements", tags=["需求管理"])


def convert_to_response(model: RequirementModel) -> RequirementResponse:
    """转换为响应模型"""
    return RequirementResponse(
        id=model.id,
        requirement_id=model.requirement_id,
        title=model.title,
        content=model.content,
        summary=model.summary,
        project_id=model.project_id,
        module=model.module,
        version=model.version,
        function_points=model.function_points or [],
        business_rules=model.business_rules or [],
        exception_scenarios=model.exception_scenarios or [],
        input_fields=model.input_fields or [],
        output_fields=model.output_fields or [],
        source=model.source,
        status=model.status,
        priority=model.priority,
        created_at=model.created_at.isoformat() if model.created_at else None,
        updated_at=model.updated_at.isoformat() if model.updated_at else None
    )


@router.post("/", response_model=BaseResponse)
async def create_requirement(
    request: RequirementCreateRequest,
    db = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    创建需求
    
    Args:
        request: 创建需求请求
        db: 数据库会话
    
    Returns:
        创建的需求
    """
    try:
        # 生成需求ID
        requirement_id = f"REQ-{uuid4().hex[:8].upper()}"
        
        # 创建需求模型
        requirement = RequirementModel(
            id=str(uuid4()),
            requirement_id=requirement_id,
            title=request.title,
            content=request.content,
            project_id=request.project_id,
            module=request.module,
            version=request.version,
            function_points=[fp.model_dump() for fp in request.function_points],
            business_rules=[br.model_dump() for br in request.business_rules],
            exception_scenarios=request.exception_scenarios,
            input_fields=[if_.model_dump() for if_ in request.input_fields],
            output_fields=request.output_fields,
            source=request.source,
            source_path=request.source_path,
            priority=request.priority,
            user_id=user_id
        )
        
        # 保存到数据库
        db.add(requirement)
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="需求创建成功",
            data={"requirement_id": requirement_id}
        )
    
    except Exception as e:
        logger.error(f"创建需求失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/parse", response_model=BaseResponse)
async def parse_requirement(
    request: RequirementParseRequest,
    user_id: str = Depends(get_current_user_id),
    service = Depends(get_req_service)
):
    """
    解析需求
    
    自动解析需求文档，提取结构化信息
    
    Args:
        request: 解析请求
        service: 需求服务
    
    Returns:
        解析结果
    """
    try:
        # 解析需求
        result = service.parse_requirement(
            text=request.text,
            file_path=request.file_path
        )
        
        if result.get("success"):
            return BaseResponse(
                success=True,
                message="需求解析成功",
                data={
                    "requirement": result.get("requirement"),
                    "summary": result.get("summary"),
                    "metrics": result.get("metrics")
                }
            )
        else:
            raise HTTPException(status_code=500, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"解析需求失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=RequirementListResponse)
async def list_requirements(
    project_id: Optional[str] = Query(None, description="项目ID"),
    module: Optional[str] = Query(None, description="模块名称"),
    status: Optional[str] = Query(None, description="状态"),
    pagination: PaginationParams = Depends(),
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    获取需求列表
    
    Args:
        project_id: 项目ID
        module: 模块名称
        status: 状态
        pagination: 分页参数
        db: 数据库会话
    
    Returns:
        需求列表
    """
    try:
        
        query = db.query(RequirementModel).filter(
            RequirementModel.user_id == user_id
        )
        
        if project_id:
            query = query.filter(RequirementModel.project_id == project_id)
        if module:
            query = query.filter(RequirementModel.module == module)
        if status:
            query = query.filter(RequirementModel.status == status)
        
        total = query.count()
        requirements = query.offset(pagination.offset).limit(pagination.page_size).all()
        
        return RequirementListResponse(
            items=[convert_to_response(r) for r in requirements],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size
        )
    
    except Exception as e:
        logger.error(f"获取需求列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{requirement_id}", response_model=BaseResponse)
async def get_requirement(
    requirement_id: str,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    获取需求详情
    
    Args:
        requirement_id: 需求ID
        db: 数据库会话
    
    Returns:
        需求详情
    """
    requirement = db.query(RequirementModel).filter(
        RequirementModel.requirement_id == requirement_id,
        RequirementModel.user_id == user_id
    ).first()
    
    if not requirement:
        raise HTTPException(status_code=404, detail="需求不存在")
    
    return BaseResponse(
        success=True,
        data=convert_to_response(requirement)
    )


@router.put("/{requirement_id}", response_model=BaseResponse)
async def update_requirement(
    requirement_id: str,
    request: RequirementUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    更新需求
    
    Args:
        requirement_id: 需求ID
        request: 更新请求
        db: 数据库会话
    
    Returns:
        更新结果
    """
    requirement = db.query(RequirementModel).filter(
        RequirementModel.requirement_id == requirement_id,
        RequirementModel.user_id == user_id
    ).first()
    
    if not requirement:
        raise HTTPException(status_code=404, detail="需求不存在")
    
    try:
        # 更新字段（禁止通过请求体改写主键与归属）
        update_data = request.model_dump(exclude_unset=True)
        for forbidden in ("id", "requirement_id", "user_id", "created_at"):
            update_data.pop(forbidden, None)
        for key, value in update_data.items():
            if hasattr(requirement, key):
                setattr(requirement, key, value)
        
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="需求更新成功"
        )
    
    except Exception as e:
        logger.error(f"更新需求失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{requirement_id}", response_model=BaseResponse)
async def delete_requirement(
    requirement_id: str,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    删除需求
    
    Args:
        requirement_id: 需求ID
        db: 数据库会话
    
    Returns:
        删除结果
    """
    requirement = db.query(RequirementModel).filter(
        RequirementModel.requirement_id == requirement_id,
        RequirementModel.user_id == user_id
    ).first()
    
    if not requirement:
        raise HTTPException(status_code=404, detail="需求不存在")
    
    try:
        db.delete(requirement)
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="需求删除成功"
        )
    
    except Exception as e:
        logger.error(f"删除需求失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))