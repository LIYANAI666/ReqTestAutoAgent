"""
测试用例API路由
提供测试用例相关的RESTful接口
"""
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks

from api.models import (
    TestCaseCreateRequest,
    TestCaseUpdateRequest,
    TestCaseGenerateRequest,
    TestCaseResponse,
    TestCaseListResponse,
    BaseResponse
)
from api.deps import get_db, get_tc_service, PaginationParams
from data import TestCaseModel
from data.database import safe_commit
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/testcases", tags=["测试用例管理"])


def convert_to_response(model: TestCaseModel) -> TestCaseResponse:
    """转换为响应模型"""
    return TestCaseResponse(
        id=model.id,
        test_id=model.test_id,
        title=model.title,
        description=model.description,
        module=model.module,
        requirement_id=model.requirement_id,
        project_id=model.project_id,
        test_method=model.test_method,
        priority=model.priority,
        status=model.status,
        preconditions=model.preconditions or [],
        steps=model.steps or [],
        expected_result=model.expected_result,
        test_data=model.test_data,
        exception_scenario=model.exception_scenario,
        is_auto=model.is_auto,
        automation_code=model.automation_code,
        tags=model.tags or [],
        needs_update=model.needs_update,
        created_at=model.created_at.isoformat() if model.created_at else None,
        updated_at=model.updated_at.isoformat() if model.updated_at else None
    )


@router.post("/", response_model=BaseResponse)
async def create_testcase(
    request: TestCaseCreateRequest,
    db = Depends(get_db)
):
    """
    创建测试用例
    
    Args:
        request: 创建请求
        db: 数据库会话
    
    Returns:
        创建的测试用例
    """
    try:
        # 生成用例ID
        test_id = f"TC-{uuid4().hex[:8].upper()}"
        
        # 创建测试用例模型
        testcase = TestCaseModel(
            id=str(uuid4()),
            test_id=test_id,
            title=request.title,
            description=request.description,
            module=request.module,
            requirement_id=request.requirement_id,
            project_id=request.project_id,
            test_method=request.test_method,
            priority=request.priority,
            preconditions=request.preconditions,
            steps=[s.model_dump() for s in request.steps],
            expected_result=request.expected_result,
            test_data=request.test_data.model_dump() if request.test_data else None,
            exception_scenario=request.exception_scenario,
            tags=request.tags
        )
        
        db.add(testcase)
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="测试用例创建成功",
            data={"test_id": test_id}
        )
    
    except Exception as e:
        logger.error(f"创建测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate", response_model=BaseResponse)
async def generate_testcases(
    request: TestCaseGenerateRequest,
    service = Depends(get_tc_service),
    background_tasks: BackgroundTasks = None
):
    """
    生成测试用例
    
    根据需求自动生成测试用例
    
    Args:
        request: 生成请求
        service: 测试用例服务
    
    Returns:
        生成的测试用例
    """
    try:
        from services import get_requirement_service
        
        requirement_service = get_requirement_service()
        
        # 如果提供了需求ID，先获取需求
        requirement = None
        if request.requirement_id:
            from data import RequirementModel, get_database
            db = get_database().get_session()
            try:
                req_model = db.query(RequirementModel).filter(
                    RequirementModel.requirement_id == request.requirement_id
                ).first()
                
                if req_model:
                    requirement = requirement_service.parse_requirement(
                        text=req_model.content
                    ).get("requirement")
            finally:
                db.close()
        
        # 如果提供了文本，直接解析
        elif request.text or request.file_path:
            result = requirement_service.parse_requirement(
                text=request.text,
                file_path=request.file_path
            )
            requirement = result.get("requirement")
        
        if not requirement:
            raise HTTPException(status_code=400, detail="未提供有效的需求")
        
        # 生成测试用例
        from core.models.testcase import TestMethod
        
        test_methods = [TestMethod(m) for m in request.test_methods]
        
        result = service.generate_test_cases(
            requirement=requirement,
            test_methods=test_methods
        )
        
        if result.get("success"):
            test_cases = result.get("test_cases", [])
            
            return BaseResponse(
                success=True,
                message=f"成功生成 {len(test_cases)} 个测试用例",
                data={
                    "test_cases": [tc.model_dump() for tc in test_cases],
                    "total_count": len(test_cases),
                    "metrics": result.get("metrics")
                }
            )
        else:
            raise HTTPException(status_code=500, detail=result.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"生成测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=TestCaseListResponse)
async def list_testcases(
    project_id: Optional[str] = Query(None, description="项目ID"),
    module: Optional[str] = Query(None, description="模块名称"),
    requirement_id: Optional[str] = Query(None, description="需求ID"),
    test_method: Optional[str] = Query(None, description="测试方法"),
    priority: Optional[str] = Query(None, description="优先级"),
    status: Optional[str] = Query(None, description="状态"),
    needs_update: Optional[bool] = Query(None, description="需要更新"),
    pagination: PaginationParams = Depends(),
    db = Depends(get_db)
):
    """
    获取测试用例列表
    
    Args:
        project_id: 项目ID
        module: 模块名称
        requirement_id: 需求ID
        test_method: 测试方法
        priority: 优先级
        status: 状态
        needs_update: 是否需要更新
        pagination: 分页参数
        db: 数据库会话
    
    Returns:
        测试用例列表
    """
    try:
        query = db.query(TestCaseModel)
        
        if project_id:
            query = query.filter(TestCaseModel.project_id == project_id)
        if module:
            query = query.filter(TestCaseModel.module == module)
        if requirement_id:
            query = query.filter(TestCaseModel.requirement_id == requirement_id)
        if test_method:
            query = query.filter(TestCaseModel.test_method == test_method)
        if priority:
            query = query.filter(TestCaseModel.priority == priority)
        if status:
            query = query.filter(TestCaseModel.status == status)
        if needs_update is not None:
            query = query.filter(TestCaseModel.needs_update == needs_update)
        
        total = query.count()
        testcases = query.offset(pagination.offset).limit(pagination.page_size).all()
        
        return TestCaseListResponse(
            items=[convert_to_response(tc) for tc in testcases],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size
        )
    
    except Exception as e:
        logger.error(f"获取测试用例列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{test_id}", response_model=BaseResponse)
async def get_testcase(
    test_id: str,
    db = Depends(get_db)
):
    """
    获取测试用例详情
    
    Args:
        test_id: 用例ID
        db: 数据库会话
    
    Returns:
        测试用例详情
    """
    testcase = db.query(TestCaseModel).filter(
        TestCaseModel.test_id == test_id
    ).first()
    
    if not testcase:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    return BaseResponse(
        success=True,
        data=convert_to_response(testcase)
    )


@router.put("/{test_id}", response_model=BaseResponse)
async def update_testcase(
    test_id: str,
    request: TestCaseUpdateRequest,
    db = Depends(get_db)
):
    """
    更新测试用例
    
    Args:
        test_id: 用例ID
        request: 更新请求
        db: 数据库会话
    
    Returns:
        更新结果
    """
    testcase = db.query(TestCaseModel).filter(
        TestCaseModel.test_id == test_id
    ).first()
    
    if not testcase:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    try:
        update_data = request.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(testcase, key):
                if key == "steps":
                    value = [s.model_dump() if hasattr(s, 'model_dump') else s for s in value]
                elif key == "test_data" and value:
                    value = value.model_dump() if hasattr(value, 'model_dump') else value
                setattr(testcase, key, value)
        
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="测试用例更新成功"
        )
    
    except Exception as e:
        logger.error(f"更新测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{test_id}", response_model=BaseResponse)
async def delete_testcase(
    test_id: str,
    db = Depends(get_db)
):
    """
    删除测试用例
    
    Args:
        test_id: 用例ID
        db: 数据库会话
    
    Returns:
        删除结果
    """
    testcase = db.query(TestCaseModel).filter(
        TestCaseModel.test_id == test_id
    ).first()
    
    if not testcase:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    try:
        db.delete(testcase)
        safe_commit(db)
        
        return BaseResponse(
            success=True,
            message="测试用例删除成功"
        )
    
    except Exception as e:
        logger.error(f"删除测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{test_id}/export", response_model=BaseResponse)
async def export_testcase(
    test_id: str,
    format: str = Query("dict", description="导出格式"),
    db = Depends(get_db)
):
    """
    导出测试用例
    
    Args:
        test_id: 用例ID
        format: 导出格式
        db: 数据库会话
    
    Returns:
        导出的测试用例
    """
    testcase = db.query(TestCaseModel).filter(
        TestCaseModel.test_id == test_id
    ).first()
    
    if not testcase:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    try:
        from services import get_testcase_service
        
        service = get_testcase_service()
        exported = service.export_test_cases([testcase], format=format)
        
        return BaseResponse(
            success=True,
            data={"exported": exported}
        )
    
    except Exception as e:
        logger.error(f"导出测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))