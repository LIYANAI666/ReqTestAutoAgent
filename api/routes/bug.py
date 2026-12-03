"""
BUG API路由
提供BUG相关的RESTful接口
"""

import json
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query

from api.models import (
    BugCreateRequest,
    BugCorrelateRequest,
    BugResponse,
    BugListResponse,
    BaseResponse
)
from api.deps import get_db, get_b_service, PaginationParams
from api.dependencies import get_current_user_id
from data import BugModel
from data.database import safe_commit
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/bugs", tags=["BUG管理"])


def convert_to_response(model: BugModel) -> BugResponse:
    """转换为响应模型"""
    return BugResponse(
        id=model.id,
        bug_id=model.bug_id,
        title=model.title,
        description=model.description,
        module=model.module,
        requirement_id=model.requirement_id,
        project_id=model.project_id,
        bug_type=model.bug_type,
        severity=model.severity,
        status=model.status,
        reproduction_steps=model.reproduction_steps or [],
        root_cause=model.root_cause,
        related_test_cases=model.related_test_cases or [],
        reporter=model.reporter,
        assignee=model.assignee,
        tags=model.tags or [],
        created_at=model.created_at.isoformat() if model.created_at else None,
        updated_at=model.updated_at.isoformat() if model.updated_at else None
    )


def _analysis_to_requirement_text(row) -> str:
    """把需求分析记录还原成可供解析的需求文本。

    主流程（上传 → 分析 → 脑图 → 用例）不会创建 ``requirements`` 记录，
    需求事实只落在 ``workflow_analyses`` 里，因此关联历史 BUG 时改为从分析记录取料。
    """
    parts: list[str] = []
    if row.source_name:
        parts.append(f"需求名称：{row.source_name}")
    if row.summary:
        parts.append(f"需求摘要：{row.summary}")
    if row.requirement_analysis:
        parts.append(
            "结构化需求事实：" + json.dumps(row.requirement_analysis, ensure_ascii=False)
        )
    if row.function_hierarchy:
        parts.append("功能层级：" + json.dumps(row.function_hierarchy, ensure_ascii=False))
    if row.test_points_data:
        parts.append("测试点：" + json.dumps(row.test_points_data, ensure_ascii=False))
    return "\n".join(parts)


def _resolve_requirement(request: BugCorrelateRequest, user_id: str):
    """按 requirement_id 优先、analysis_id 兜底解析出需求对象；解析不出返回 None。"""
    from data import RequirementModel, get_database

    text: Optional[str] = None
    db = get_database().get_session()
    try:
        if request.requirement_id:
            req_model = (
                db.query(RequirementModel)
                .filter(
                    RequirementModel.requirement_id == request.requirement_id,
                    RequirementModel.user_id == user_id,
                )
                .first()
            )
            if req_model:
                text = req_model.content

        if text is None and request.analysis_id:
            from data.entities.workflow_entity import WorkflowAnalysisEntity

            row = (
                db.query(WorkflowAnalysisEntity)
                .filter(
                    WorkflowAnalysisEntity.analysis_id == request.analysis_id,
                    WorkflowAnalysisEntity.user_id == user_id,
                )
                .first()
            )
            if row:
                text = _analysis_to_requirement_text(row)
    finally:
        db.close()

    if not text:
        return None

    from services import get_requirement_service

    result = get_requirement_service().parse_requirement(text=text)
    return result.get("requirement")


@router.post("/", response_model=BaseResponse)
async def create_bug(
    request: BugCreateRequest,
    db = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    创建BUG
    
    Args:
        request: 创建请求
        db: 数据库会话
    
    Returns:
        创建的BUG
    """
    try:
        # 生成BUG ID
        bug_id = f"BUG-{uuid4().hex[:8].upper()}"
        
        # 创建BUG模型
        bug = BugModel(
            id=str(uuid4()),
            bug_id=bug_id,
            title=request.title,
            description=request.description,
            module=request.module,
            requirement_id=request.requirement_id,
            project_id=request.project_id,
            bug_type=request.bug_type,
            severity=request.severity,
            reproduction_steps=request.reproduction_steps,
            tags=request.tags,
            user_id=user_id
        )
        
        db.add(bug)
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="BUG创建成功",
            data={"bug_id": bug_id}
        )
    
    except Exception as e:
        logger.error(f"创建BUG失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/correlate", response_model=BaseResponse)
async def correlate_bugs(
    request: BugCorrelateRequest,
    user_id: str = Depends(get_current_user_id),
    service = Depends(get_b_service)
):
    """
    关联BUG
    
    根据需求关联历史BUG，补充异常测试场景
    
    Args:
        request: 关联请求
        service: BUG服务
    
    Returns:
        关联结果
    """
    try:
        requirement = _resolve_requirement(request, user_id)
        if not requirement:
            raise HTTPException(status_code=404, detail="需求不存在")
        
        # 获取历史BUG
        historical_bugs = []
        if request.historical_bug_ids:
            from data import BugModel, get_database
            db = get_database().get_session()
            try:
                bugs = db.query(BugModel).filter(
                    BugModel.bug_id.in_(request.historical_bug_ids),
                    BugModel.user_id == user_id
                ).all()
                historical_bugs = bugs
            finally:
                db.close()
        
        # 关联BUG
        result = service.correlate_bugs(
            requirement=requirement,
            historical_bugs=historical_bugs
        )
        
        if result.get("success"):
            return BaseResponse(
                success=True,
                message="BUG关联成功",
                data={
                    "similar_bugs": [
                        {
                            "bug": {
                                "bug_id": item["bug"].bug_id,
                                "title": item["bug"].title,
                                "severity": item["bug"].severity
                            },
                            "similarity_score": item["similarity_score"],
                            "similarity_reasons": item["similarity_reasons"],
                            "lessons_learned": item["lessons_learned"]
                        }
                        for item in result.get("similar_bugs", [])
                    ],
                    "bug_analysis": result.get("bug_analysis"),
                    "exception_test_cases": [
                        tc.model_dump() 
                        for tc in result.get("exception_test_cases", [])
                    ],
                    "risk_assessment": result.get("risk_assessment")
                }
            )
        else:
            raise HTTPException(status_code=500, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"BUG关联失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=BugListResponse)
async def list_bugs(
    project_id: Optional[str] = Query(None, description="项目ID"),
    module: Optional[str] = Query(None, description="模块名称"),
    severity: Optional[str] = Query(None, description="严重程度"),
    status: Optional[str] = Query(None, description="状态"),
    requirement_id: Optional[str] = Query(None, description="需求ID"),
    pagination: PaginationParams = Depends(),
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    获取BUG列表
    
    Args:
        project_id: 项目ID
        module: 模块名称
        severity: 严重程度
        status: 状态
        requirement_id: 需求ID
        pagination: 分页参数
        db: 数据库会话
    
    Returns:
        BUG列表
    """
    try:
        query = db.query(BugModel).filter(BugModel.user_id == user_id)
        
        if project_id:
            query = query.filter(BugModel.project_id == project_id)
        if module:
            query = query.filter(BugModel.module == module)
        if severity:
            query = query.filter(BugModel.severity == severity)
        if status:
            query = query.filter(BugModel.status == status)
        if requirement_id:
            query = query.filter(BugModel.requirement_id == requirement_id)
        
        total = query.count()
        bugs = query.offset(pagination.offset).limit(pagination.page_size).all()
        
        return BugListResponse(
            items=[convert_to_response(b) for b in bugs],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size
        )
    
    except Exception as e:
        logger.error(f"获取BUG列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{bug_id}", response_model=BaseResponse)
async def get_bug(
    bug_id: str,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    获取BUG详情
    
    Args:
        bug_id: BUG ID
        db: 数据库会话
    
    Returns:
        BUG详情
    """
    bug = db.query(BugModel).filter(
        BugModel.bug_id == bug_id,
        BugModel.user_id == user_id
    ).first()
    
    if not bug:
        raise HTTPException(status_code=404, detail="BUG不存在")
    
    return BaseResponse(
        success=True,
        data=convert_to_response(bug)
    )


@router.put("/{bug_id}/resolve", response_model=BaseResponse)
async def resolve_bug(
    bug_id: str,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    解决BUG
    
    Args:
        bug_id: BUG ID
        db: 数据库会话
    
    Returns:
        解决结果
    """
    bug = db.query(BugModel).filter(
        BugModel.bug_id == bug_id,
        BugModel.user_id == user_id
    ).first()
    
    if not bug:
        raise HTTPException(status_code=404, detail="BUG不存在")
    
    try:
        from datetime import datetime
        bug.status = "resolved"
        bug.resolved_at = datetime.utcnow()
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="BUG已解决"
        )
    
    except Exception as e:
        logger.error(f"解决BUG失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{bug_id}/close", response_model=BaseResponse)
async def close_bug(
    bug_id: str,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    关闭BUG
    
    Args:
        bug_id: BUG ID
        db: 数据库会话
    
    Returns:
        关闭结果
    """
    bug = db.query(BugModel).filter(
        BugModel.bug_id == bug_id,
        BugModel.user_id == user_id
    ).first()
    
    if not bug:
        raise HTTPException(status_code=404, detail="BUG不存在")
    
    try:
        bug.status = "closed"
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="BUG已关闭"
        )
    
    except Exception as e:
        logger.error(f"关闭BUG失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{bug_id}", response_model=BaseResponse)
async def delete_bug(
    bug_id: str,
    user_id: str = Depends(get_current_user_id),
    db = Depends(get_db)
):
    """
    删除BUG
    
    Args:
        bug_id: BUG ID
        db: 数据库会话
    
    Returns:
        删除结果
    """
    bug = db.query(BugModel).filter(
        BugModel.bug_id == bug_id,
        BugModel.user_id == user_id
    ).first()
    
    if not bug:
        raise HTTPException(status_code=404, detail="BUG不存在")
    
    try:
        db.delete(bug)
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="BUG删除成功"
        )
    
    except Exception as e:
        logger.error(f"删除BUG失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))