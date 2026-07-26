"""
变更检测API路由
提供需求变更检测相关的RESTful接口
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from api.models import (
    ChangeDetectionRequest,
    BaseResponse
)
from api.deps import get_change_service
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/changes", tags=["变更检测"])


@router.post("/detect", response_model=BaseResponse)
async def detect_changes(
    request: ChangeDetectionRequest,
    service = Depends(get_change_service)
):
    """
    检测需求变更
    
    Args:
        request: 变更检测请求
        service: 变更检测服务
    
    Returns:
        变更检测结果
    """
    try:
        result = service.detect_requirement_change(
            requirement_id=request.requirement_id,
            new_content=request.new_content,
            new_version=request.new_version
        )
        
        if result.get("success"):
            return BaseResponse(
                success=True,
                message="变更检测完成",
                data={
                    "changes": result.get("changes", []),
                    "affected_test_cases": result.get("affected_test_cases", []),
                    "impact_analysis": result.get("impact_analysis", {}),
                    "metrics": result.get("metrics", {})
                }
            )
        else:
            raise HTTPException(status_code=400, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"检测变更失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", response_model=BaseResponse)
async def batch_detect_changes(
    project_id: Optional[str] = Query(None, description="项目ID"),
    service = Depends(get_change_service)
):
    """
    批量检测项目中所有需求的变更
    
    Args:
        project_id: 项目ID
        service: 变更检测服务
    
    Returns:
        批量变更检测结果
    """
    try:
        result = service.batch_detect_changes(project_id=project_id)
        
        if result.get("success"):
            return BaseResponse(
                success=True,
                message="批量变更检测完成",
                data={
                    "changes": result.get("changes", []),
                    "metrics": result.get("metrics", {})
                }
            )
        else:
            raise HTTPException(status_code=400, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量检测变更失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{requirement_id}/affected", response_model=BaseResponse)
async def get_affected_test_cases(
    requirement_id: str,
    service = Depends(get_change_service)
):
    """
    获取受需求变更影响的测试用例列表
    
    Args:
        requirement_id: 需求ID
        service: 变更检测服务
    
    Returns:
        受影响的测试用例列表
    """
    try:
        affected_cases = service.get_affected_test_cases(requirement_id)
        
        return BaseResponse(
            success=True,
            data={"affected_test_cases": affected_cases}
        )
    
    except Exception as e:
        logger.error(f"获取受影响测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{requirement_id}/report", response_model=BaseResponse)
async def get_change_report(
    requirement_id: str,
    service = Depends(get_change_service)
):
    """
    获取变更影响报告
    
    Args:
        requirement_id: 需求ID
        service: 变更检测服务
    
    Returns:
        变更影响报告
    """
    try:
        result = service.generate_change_report(requirement_id)
        
        if result.get("success"):
            return BaseResponse(
                success=True,
                data={"report": result.get("report")}
            )
        else:
            raise HTTPException(status_code=400, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"生成变更报告失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/testcases/update-status", response_model=BaseResponse)
async def update_test_cases_status(
    test_case_ids: List[str],
    needs_update: bool = False,
    service = Depends(get_change_service)
):
    """
    更新测试用例状态
    
    Args:
        test_case_ids: 测试用例ID列表
        needs_update: 是否需要更新
        service: 变更检测服务
    
    Returns:
        更新结果
    """
    try:
        result = service.update_test_cases_status(
            test_case_ids=test_case_ids,
            needs_update=needs_update
        )
        
        if result.get("success"):
            return BaseResponse(
                success=True,
                message=f"已更新 {result.get('updated_count')} 个测试用例",
                data={"updated_count": result.get("updated_count")}
            )
        else:
            raise HTTPException(status_code=400, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新测试用例状态失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))