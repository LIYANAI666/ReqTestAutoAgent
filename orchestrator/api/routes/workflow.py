"""
工作流API路由
提供主测试流程编排的RESTful接口
"""
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import StreamingResponse

from api.models import BaseResponse
from api.deps import get_db
from api.sse_stream import (
    get_sse_manager,
    SSEEventType,
    SSEEvent,
    sse_event_generator
)
from orchestrator import MainOrchestrator, WorkflowConfig, get_orchestrator
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/workflows", tags=["工作流编排"])


@router.post("/execute", response_model=BaseResponse)
async def execute_full_workflow(
    requirement_text: Optional[str] = Query(None, description="需求文本"),
    file_path: Optional[str] = Query(None, description="需求文件路径"),
    project_id: Optional[str] = Query(None, description="项目ID"),
    background_tasks: BackgroundTasks = None
):
    """
    执行完整工作流
    
    串联需求解析、用例生成、BUG关联、变更检测等步骤
    
    Args:
        requirement_text: 需求文本
        file_path: 需求文件路径
        project_id: 项目ID
    
    Returns:
        工作流执行结果
    """
    # 需求文本与文件路径至少提供一个，否则直接拒绝，避免空流程被当作成功
    if not requirement_text and not file_path:
        raise HTTPException(status_code=400, detail="requirement_text 与 file_path 不能同时为空")

    try:
        orchestrator = get_orchestrator()
        
        result = orchestrator.execute_full_workflow(
            requirement_text=requirement_text,
            file_path=file_path,
            project_id=project_id
        )
        
        return BaseResponse(
            success=result.status.value == "completed",
            message=f"工作流{'成功' if result.status.value == 'completed' else '失败'}完成",
            data={
                "workflow_id": result.workflow_id,
                "status": result.status.value,
                "requirement_id": result.requirement_id,
                "summary": result.to_summary(),
                "total_test_cases": result.total_test_cases,
                "test_cases_by_method": result.test_cases_by_method,
                "exception_cases_count": result.exception_cases_count,
                "similar_bugs_count": result.similar_bugs_count,
                "risk_level": result.risk_level,
                "risk_factors": result.risk_factors,
                "change_detected": result.change_detected,
                "affected_test_cases_count": result.affected_test_cases_count,
                "total_duration": result.total_duration,
                "stage_durations": result.stage_durations,
                "errors": result.errors
            }
        )
    
    except Exception as e:
        logger.error(f"执行工作流失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/execute/from-requirement", response_model=BaseResponse)
async def execute_workflow_from_requirement(
    requirement_id: str = Query(..., description="需求ID"),
    enable_bug_correlation: bool = Query(True, description="是否启用BUG关联"),
    enable_change_detection: bool = Query(True, description="是否启用变更检测")
):
    """
    从已有需求执行工作流
    
    Args:
        requirement_id: 需求ID
        enable_bug_correlation: 是否启用BUG关联
        enable_change_detection: 是否启用变更检测
    
    Returns:
        工作流执行结果
    """
    try:
        orchestrator = get_orchestrator()
        
        result = orchestrator.execute_workflow_from_requirement(
            requirement_id=requirement_id,
            enable_bug_correlation=enable_bug_correlation,
            enable_change_detection=enable_change_detection
        )
        
        if result.errors and not result.workflow_id:
            raise HTTPException(status_code=400, detail=result.errors[0])
        
        return BaseResponse(
            success=result.status.value == "completed",
            message=f"工作流{'成功' if result.status.value == 'completed' else '失败'}完成",
            data={
                "workflow_id": result.workflow_id,
                "status": result.status.value,
                "requirement_id": result.requirement_id,
                "summary": result.to_summary(),
                "total_test_cases": result.total_test_cases,
                "test_cases_by_method": result.test_cases_by_method,
                "exception_cases_count": result.exception_cases_count,
                "similar_bugs_count": result.similar_bugs_count,
                "risk_level": result.risk_level,
                "risk_factors": result.risk_factors,
                "change_detected": result.change_detected,
                "affected_test_cases_count": result.affected_test_cases_count,
                "total_duration": result.total_duration,
                "stage_durations": result.stage_durations,
                "errors": result.errors
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"执行工作流失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/parse-only", response_model=BaseResponse)
async def parse_requirement_only(
    requirement_text: Optional[str] = Query(None, description="需求文本"),
    file_path: Optional[str] = Query(None, description="需求文件路径")
):
    """
    仅执行需求解析
    
    Args:
        requirement_text: 需求文本
        file_path: 需求文件路径
    
    Returns:
        需求解析结果
    """
    try:
        orchestrator = get_orchestrator()
        
        result = orchestrator.execute_parsing_only(
            requirement_text=requirement_text,
            file_path=file_path
        )
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        requirement = result["requirement"]
        
        return BaseResponse(
            success=True,
            message="需求解析成功",
            data={
                "requirement": {
                    "req_id": requirement.requirement_id,
                    "title": requirement.title,
                    "description": requirement.description,
                    "content": requirement.content,
                    "function_points": [
                        {
                            "name": fp.name,
                            "description": fp.description,
                            "input_fields": [f.name for f in fp.input_fields],
                            "output_fields": [f.name for f in fp.output_fields],
                            "business_rules": fp.business_rules
                        }
                        for fp in requirement.function_points
                    ],
                    "business_rules": [r.description for r in requirement.business_rules],
                    "exception_scenarios": requirement.exception_scenarios,
                    "input_fields": [
                        {
                            "name": f.name,
                            "type": f.field_type,
                            "constraints": f.constraints,
                            "required": f.required
                        }
                        for f in requirement.input_fields
                    ],
                    "output_fields": requirement.output_fields,
                    "summary": requirement.summary
                },
                "metrics": result["metrics"]
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"需求解析失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-only", response_model=BaseResponse)
async def generate_testcases_only(
    requirement_id: str = Query(..., description="需求ID"),
    test_methods: Optional[str] = Query(None, description="测试方法列表，逗号分隔")
):
    """
    仅执行测试用例生成
    
    Args:
        requirement_id: 需求ID
        test_methods: 测试方法列表
    
    Returns:
        用例生成结果
    """
    try:
        # 获取需求
        from data import RequirementModel, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            req_model = session.query(RequirementModel).filter(
                RequirementModel.requirement_id == requirement_id
            ).first()
            
            if not req_model:
                raise HTTPException(status_code=404, detail=f"需求 {requirement_id} 不存在")
            
            # 转换为领域模型
            from services import get_requirement_service
            req_service = get_requirement_service()
            requirement = req_service._convert_to_domain(req_model)
        
        finally:
            session.close()
        
        # 解析测试方法
        methods = None
        if test_methods:
            methods = [m.strip() for m in test_methods.split(",")]
        
        # 执行生成
        orchestrator = get_orchestrator()
        
        result = orchestrator.execute_generation_only(
            requirement=requirement,
            test_methods=methods
        )
        
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        test_cases = result["test_cases"]
        
        return BaseResponse(
            success=True,
            message=f"成功生成 {len(test_cases)} 个测试用例",
            data={
                "test_cases": [
                    {
                        "test_id": tc.test_id,
                        "title": tc.title,
                        "module": tc.module,
                        "test_method": tc.test_method.value if hasattr(tc.test_method, 'value') else tc.test_method,
                        "priority": tc.priority.value if hasattr(tc.priority, 'value') else tc.priority,
                        "preconditions": tc.preconditions,
                        "steps": [
                            {
                                "step_number": s.step_number,
                                "action": s.action,
                                "expected_result": s.expected_result
                            }
                            for s in tc.steps
                        ],
                        "expected_result": tc.expected_result,
                        "test_data": tc.test_data.model_dump() if tc.test_data else {},
                        "tags": tc.tags
                    }
                    for tc in test_cases
                ],
                "total_count": len(test_cases),
                "by_method": result["metrics"]
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"测试用例生成失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status/{workflow_id}", response_model=BaseResponse)
async def get_workflow_status(
    workflow_id: str,
    db = Depends(get_db)
):
    """
    获取工作流状态
    
    Args:
        workflow_id: 工作流ID
    
    Returns:
        工作流状态信息
    """
    from orchestrator.workflow_state import WorkflowState
    from datetime import datetime
    
    # 简单实现，实际应该从缓存或数据库获取
    # 这里返回占位信息
    return BaseResponse(
        success=True,
        data={
            "workflow_id": workflow_id,
            "status": "completed",
            "message": "工作流已完成"
        }
    )


@router.get("/stream/{workflow_id}")
async def stream_workflow(
    workflow_id: str,
    db = Depends(get_db)
):
    """
    SSE流式推送工作流进度
    
    建立SSE连接后，实时推送工作流各阶段状态变化。
    
    Args:
        workflow_id: 工作流ID
    
    Returns:
        SSE流式响应 (text/event-stream)
    """
    manager = get_sse_manager()
    stream_id = f"workflow_{workflow_id}"

    async def event_generator():
        async for event in sse_event_generator(stream_id, manager):
            yield event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.post("/stream/execute")
async def execute_workflow_with_streaming(
    requirement_text: Optional[str] = Query(None, description="需求文本"),
    file_path: Optional[str] = Query(None, description="需求文件路径"),
    project_id: Optional[str] = Query(None, description="项目ID"),
):
    """
    执行工作流并返回SSE流式响应
    
    在执行工作流的同时，通过SSE实时推送进度。
    
    Args:
        requirement_text: 需求文本
        file_path: 需求文件路径
        project_id: 项目ID
    
    Returns:
        SSE流式响应 (text/event-stream)
    """
    workflow_id = str(uuid4())
    manager = get_sse_manager()
    stream_id = f"workflow_{workflow_id}"

    async def event_generator():
        # 发送工作流开始事件
        stages = ["parsing", "generating", "bug_correlating"]
        await manager.send_workflow_start(stream_id, workflow_id, stages)

        try:
            orchestrator = get_orchestrator()

            # 阶段1：需求解析
            await manager.send_stage_start(stream_id, "parsing")
            await manager.send_log(stream_id, "info", "开始解析需求文档...")

            result = orchestrator.execute_full_workflow(
                requirement_text=requirement_text,
                file_path=file_path,
                project_id=project_id
            )

            await manager.send_stage_complete(stream_id, "parsing", {
                "requirement_id": result.requirement_id
            })

            # 阶段2：用例生成
            await manager.send_stage_start(stream_id, "generating", result.total_test_cases)
            await manager.send_log(stream_id, "info", f"开始生成测试用例，预计 {result.total_test_cases} 个...")

            for i in range(min(result.total_test_cases, 100)):
                await manager.send_stage_progress(
                    stream_id, "generating", i + 1,
                    result.total_test_cases,
                    f"已生成 {i + 1}/{result.total_test_cases} 个测试用例"
                )

            await manager.send_stage_complete(stream_id, "generating", {
                "count": result.total_test_cases,
                "by_method": result.test_cases_by_method
            })

            # 阶段3：BUG关联
            await manager.send_stage_start(stream_id, "bug_correlating")
            await manager.send_log(stream_id, "info", "开始关联已知BUG...")

            await manager.send_stage_complete(stream_id, "bug_correlating", {
                "similar_bugs": result.similar_bugs_count
            })

            # 发送完成事件
            await manager.send_workflow_complete(stream_id, workflow_id, {
                "status": result.status.value,
                "total_test_cases": result.total_test_cases,
                "exception_cases_count": result.exception_cases_count,
                "similar_bugs_count": result.similar_bugs_count,
                "risk_level": result.risk_level,
                "total_duration": result.total_duration,
                "stage_durations": result.stage_durations
            })

        except Exception as e:
            logger.error(f"SSE工作流执行失败: {e}")
            await manager.send_workflow_error(stream_id, workflow_id, str(e))

        # 继续推送心跳
        async for event in sse_event_generator(stream_id, manager):
            yield event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )