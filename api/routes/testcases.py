"""
测试用例RESTful API路由
提供测试用例的CRUD接口和用户隔离的测试用例库操作
"""
import time
from typing import Any, Dict, List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query, Request, File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, text
from sqlalchemy.exc import OperationalError

from data.database import get_session, safe_commit
from data.repositories.testcase_repository import (
    TestCaseRepository,
    TestSuiteRepository,
    TestRunRepository,
    TestExecutionRepository
)
from data.entities.testcase_entity import (
    TestCaseEntity,
    TestSuiteEntity,
    TestRunEntity,
    TestExecutionEntity,
    TestCaseAuditEntity,
    TestCaseVersionEntity
)
from core.models.base import TestCaseType, TestMethod, Priority, TestCaseStatus, Status
from api.dependencies import get_current_user_id, get_current_user
from utils.redis_cache import get_redis
from services.audit_service import AuditService
from services.testcase_version_service import TestCaseVersionService
from services.test_run_service import (
    MAX_JUNIT_BYTES,
    TestRunImportError,
    import_junit_xml,
    recalculate_run_stats,
)
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/testcases", tags=["testcases"])


# Pydantic模型
class TestCaseCreateRequest(BaseModel):
    """测试用例创建请求"""
    title: str = Field(..., description="测试用例标题")
    description: Optional[str] = Field(None, description="测试用例描述")
    test_type: str = Field(..., description="测试类型")
    test_method: str = Field(..., description="测试方法")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    module: Optional[str] = Field(None, description="模块名称")
    priority: str = Field("P2", description="优先级")
    preconditions: Optional[List[str]] = Field(None, description="前置条件")
    steps: Optional[List[str]] = Field(None, description="测试步骤")
    postconditions: Optional[List[str]] = Field(None, description="后置条件")
    test_data: Optional[Dict[str, Any]] = Field(None, description="测试数据")
    expected_result: Optional[str] = Field(None, description="预期结果")
    is_automated: bool = Field(False, description="是否自动化")
    automation_code: Optional[str] = Field(None, description="自动化测试代码")
    author: Optional[str] = Field(None, description="作者")
    reviewer: Optional[str] = Field(None, description="评审人")
    tags: Optional[List[str]] = Field(None, description="标签")


class TestCaseUpdateRequest(BaseModel):
    """测试用例更新请求"""
    title: Optional[str] = Field(None, description="测试用例标题")
    description: Optional[str] = Field(None, description="测试用例描述")
    test_type: Optional[str] = Field(None, description="测试类型")
    test_method: Optional[str] = Field(None, description="测试方法")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    module: Optional[str] = Field(None, description="模块名称")
    priority: Optional[str] = Field(None, description="优先级")
    status: Optional[str] = Field(None, description="状态")
    preconditions: Optional[List[str]] = Field(None, description="前置条件")
    steps: Optional[List[str]] = Field(None, description="测试步骤")
    postconditions: Optional[List[str]] = Field(None, description="后置条件")
    test_data: Optional[Dict[str, Any]] = Field(None, description="测试数据")
    expected_result: Optional[str] = Field(None, description="预期结果")
    case_no: Optional[str] = Field(None, description="用例编号")
    main_function: Optional[str] = Field(None, description="主功能")
    sub_function: Optional[str] = Field(None, description="子功能")
    test_result: Optional[str] = Field(None, description="测试结果")
    is_automated: Optional[bool] = Field(None, description="是否自动化")
    automation_code: Optional[str] = Field(None, description="自动化测试代码")
    author: Optional[str] = Field(None, description="作者")
    reviewer: Optional[str] = Field(None, description="评审人")
    tags: Optional[List[str]] = Field(None, description="标签")


class TestSuiteCreateRequest(BaseModel):
    """测试套件创建请求"""
    name: str = Field(..., description="套件名称")
    description: Optional[str] = Field(None, description="套件描述")
    project_id: Optional[str] = Field(None, description="项目ID")
    module: Optional[str] = Field(None, description="模块名称")
    test_type: Optional[str] = Field(None, description="测试类型")
    environment: Optional[str] = Field(None, description="测试环境")
    timeout: Optional[int] = Field(None, description="超时时间(秒)")
    author: Optional[str] = Field(None, description="作者")


class TestRunCreateRequest(BaseModel):
    """测试运行创建请求"""
    suite_id: str = Field(..., description="套件ID")
    environment: Optional[str] = Field(None, description="测试环境")
    executor: Optional[str] = Field(None, description="执行人员")
    project_id: Optional[str] = Field(None, description="归属项目")
    version_id: Optional[str] = Field(None, description="归属项目版本")


class TestExecutionCreateRequest(BaseModel):
    """测试执行记录创建请求"""
    test_id: str = Field(..., description="测试用例ID")
    run_id: str = Field(..., description="测试运行ID")
    status: str = Field(..., description="执行状态(passed/failed/blocked)")
    actual_result: Optional[str] = Field(None, description="实际结果")
    error_message: Optional[str] = Field(None, description="错误信息")
    screenshot_path: Optional[str] = Field(None, description="截图路径")
    execution_time: Optional[float] = Field(None, description="执行耗时(秒)")
    executor: Optional[str] = Field(None, description="执行人员")


class TestCaseStatsResponse(BaseModel):
    """测试用例统计响应"""
    by_type: Dict[str, int] = Field(..., description="按类型统计")
    by_priority: Dict[str, int] = Field(..., description="按优先级统计")
    total: int = Field(..., description="总数")


# ==================== 用户隔离测试用例库模型 ====================

class LibraryTestCaseCreateRequest(BaseModel):
    """用户测试用例库创建请求"""
    title: str = Field(..., description="测试用例标题")
    description: Optional[str] = Field(None, description="测试用例描述")
    test_type: Optional[str] = Field("UI测试", description="测试类型")
    test_method: Optional[str] = Field("等价类划分", description="测试方法")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    module: Optional[str] = Field(None, description="模块名称")
    priority: Optional[str] = Field("P2", description="优先级")
    preconditions: Optional[Any] = Field(None, description="前置条件（支持字符串或列表）")
    steps: Optional[Any] = Field(None, description="测试步骤（支持字符串或列表）")
    test_steps: Optional[str] = Field(None, description="测试步骤（前端兼容字段，字符串格式）", alias="test_steps")
    postconditions: Optional[List[str]] = Field(None, description="后置条件")
    test_data: Optional[Any] = Field(None, description="测试数据（支持字符串或字典）")
    expected_result: Optional[str] = Field(None, description="预期结果")
    is_automated: Optional[bool] = Field(False, description="是否自动化")
    automation_code: Optional[str] = Field(None, description="自动化测试代码")
    author: Optional[str] = Field(None, description="作者")
    reviewer: Optional[str] = Field(None, description="评审人")
    tags: Optional[List[str]] = Field(None, description="标签")
    test_id: Optional[str] = Field(None, description="自定义测试用例ID，不提供则自动生成")
    status: Optional[str] = Field(None, description="用例状态（前端兼容字段）")

    model_config = ConfigDict(extra="allow")

    def _normalize_steps(self) -> Optional[List[str]]:
        """将 test_steps 字符串或 steps 列表统一转换为列表"""
        raw = self.steps
        # 如果前端发送了 test_steps 字符串，优先使用
        if self.test_steps and isinstance(self.test_steps, str):
            lines = [s.strip() for s in self.test_steps.split('\n') if s.strip()]
            if lines:
                return lines
        if raw is None:
            return None
        if isinstance(raw, list):
            return [str(s) for s in raw]
        if isinstance(raw, str):
            lines = [s.strip() for s in raw.split('\n') if s.strip()]
            return lines if lines else None
        return None

    def _normalize_preconditions(self) -> Optional[List[str]]:
        """将 preconditions 字符串或列表统一转换为列表"""
        raw = self.preconditions
        if raw is None:
            return None
        if isinstance(raw, list):
            return [str(s) for s in raw]
        if isinstance(raw, str) and raw.strip():
            return [raw.strip()]
        return None

    def _normalize_test_data(self) -> Optional[Dict[str, Any]]:
        """将 test_data 字符串或字典统一转换为字典"""
        raw = self.test_data
        if raw is None:
            return None
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str) and raw.strip():
            return {"value": raw.strip()}
        return None


class LibraryTestCaseUpdateRequest(BaseModel):
    """用户测试用例库更新请求"""
    title: Optional[str] = Field(None, description="测试用例标题")
    description: Optional[str] = Field(None, description="测试用例描述")
    test_type: Optional[str] = Field(None, description="测试类型")
    test_method: Optional[str] = Field(None, description="测试方法")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    module: Optional[str] = Field(None, description="模块名称")
    priority: Optional[str] = Field(None, description="优先级")
    status: Optional[str] = Field(None, description="状态")
    preconditions: Optional[Any] = Field(None, description="前置条件（支持字符串或列表）")
    steps: Optional[Any] = Field(None, description="测试步骤（支持字符串或列表）")
    test_steps: Optional[str] = Field(None, description="测试步骤（前端兼容字段）", alias="test_steps")
    postconditions: Optional[List[str]] = Field(None, description="后置条件")
    test_data: Optional[Any] = Field(None, description="测试数据（支持字符串或字典）")
    expected_result: Optional[str] = Field(None, description="预期结果")
    is_automated: Optional[bool] = Field(None, description="是否自动化")
    automation_code: Optional[str] = Field(None, description="自动化测试代码")
    author: Optional[str] = Field(None, description="作者")
    reviewer: Optional[str] = Field(None, description="评审人")
    tags: Optional[List[str]] = Field(None, description="标签")
    version: Optional[int] = Field(None, description="乐观锁版本号，必须与当前版本匹配")

    model_config = ConfigDict(extra="allow")

    def _normalize_steps(self) -> Optional[List[str]]:
        """将 test_steps 字符串或 steps 列表统一转换为列表"""
        raw = self.steps
        if self.test_steps and isinstance(self.test_steps, str):
            lines = [s.strip() for s in self.test_steps.split('\n') if s.strip()]
            if lines:
                return lines
        if raw is None:
            return None
        if isinstance(raw, list):
            return [str(s) for s in raw]
        if isinstance(raw, str):
            lines = [s.strip() for s in raw.split('\n') if s.strip()]
            return lines if lines else None
        return None

    def _normalize_preconditions(self) -> Optional[List[str]]:
        """将 preconditions 字符串或列表统一转换为列表"""
        raw = self.preconditions
        if raw is None:
            return None
        if isinstance(raw, list):
            return [str(s) for s in raw]
        if isinstance(raw, str) and raw.strip():
            return [raw.strip()]
        return None

    def _normalize_test_data(self) -> Optional[Dict[str, Any]]:
        """将 test_data 字符串或字典统一转换为字典"""
        raw = self.test_data
        if raw is None:
            return None
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str) and raw.strip():
            return {"value": raw.strip()}
        return None


class BatchTestCaseCreateRequest(BaseModel):
    """批量创建测试用例请求"""
    cases: List[LibraryTestCaseCreateRequest] = Field(..., description="测试用例列表")


class BatchTestCaseUpdateRequest(BaseModel):
    """批量更新测试用例请求"""
    cases: List[Dict[str, Any]] = Field(..., description="包含id和更新字段的测试用例列表")


class BatchDeleteRequest(BaseModel):
    """批量删除请求"""
    ids: List[int] = Field(..., description="要删除的测试用例ID列表")


class LibraryTestCaseListResponse(BaseModel):
    """测试用例库列表响应"""
    items: List[Dict[str, Any]] = Field(..., description="测试用例列表")
    total: int = Field(..., description="总数")
    page: int = Field(..., description="当前页")
    page_size: int = Field(..., description="每页大小")
    total_pages: int = Field(..., description="总页数")


class LibraryTestCaseStatsResponse(BaseModel):
    """用户测试用例库统计响应"""
    by_type: Dict[str, int] = Field(default_factory=dict, description="按类型统计")
    by_priority: Dict[str, int] = Field(default_factory=dict, description="按优先级统计")
    by_status: Dict[str, int] = Field(default_factory=dict, description="按状态统计")
    by_module: Dict[str, int] = Field(default_factory=dict, description="按模块统计")
    total: int = Field(0, description="总数")


@router.get("/stats", response_model=TestCaseStatsResponse)
async def get_test_case_stats(
    project_id: Optional[str] = Query(None, description="项目ID"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取测试用例统计"""
    repo = TestCaseRepository(session)
    
    by_type = repo.get_stats_by_type(project_id, user_id=user_id)
    by_priority = repo.get_stats_by_priority(project_id, user_id=user_id)
    total = sum(by_type.values())
    
    return {
        "by_type": by_type,
        "by_priority": by_priority,
        "total": total
    }


# 测试套件接口
@router.get("/suites", response_model=List[Dict[str, Any]])
async def get_test_suites(
    project_id: Optional[str] = Query(None, description="项目ID"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取测试套件列表"""
    repo = TestSuiteRepository(session)
    
    if project_id:
        suites = repo.find_by_project(project_id)
    else:
        suites = repo.get_all()
    
    return [suite.to_dict() for suite in suites if suite.user_id == user_id]


@router.post("/suites", response_model=Dict[str, Any])
async def create_test_suite(
    request: TestSuiteCreateRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """创建测试套件"""
    repo = TestSuiteRepository(session)
    
    # 生成唯一的套件ID
    count = repo.count([])
    suite_id = f"TS-{str(count + 1).zfill(4)}"
    
    # 验证测试类型
    test_type_enum = None
    if request.test_type:
        try:
            test_type_enum = TestCaseType(request.test_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试类型: {request.test_type}")
    
    suite = TestSuiteEntity(
        suite_id=suite_id,
        name=request.name,
        description=request.description,
        project_id=request.project_id,
        module=request.module,
        user_id=user_id,
        test_type=test_type_enum,
        environment=request.environment,
        timeout=request.timeout,
        author=request.author,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )
    
    result = repo.create(suite)
    safe_commit(session)
    
    return result.to_dict()


# 测试运行接口
@router.get("/runs", response_model=List[Dict[str, Any]])
async def get_test_runs(
    suite_id: Optional[str] = Query(None, description="套件ID"),
    version_id: Optional[str] = Query(None, description="版本ID过滤"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取当前用户的测试运行列表"""
    repo = TestRunRepository(session)

    if suite_id:
        runs = repo.find_by_suite(suite_id)
    else:
        runs = repo.find_by_user(user_id)

    items = [run.to_dict() for run in runs if run.user_id == user_id]
    if version_id:
        items = [item for item in items if item.get("version_id") == version_id]
    return items


@router.post("/runs", response_model=Dict[str, Any])
async def create_test_run(
    request: TestRunCreateRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """创建测试运行"""
    repo = TestRunRepository(session)
    suite_repo = TestSuiteRepository(session)
    
    # 验证套件是否存在且属于当前用户
    suite = suite_repo.get_by_suite_id(request.suite_id)
    if not suite or suite.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"套件不存在: {request.suite_id}")
    
    # 生成唯一的运行ID
    count = repo.count([])
    run_id = f"TR-{str(count + 1).zfill(4)}"
    
    run = TestRunEntity(
        run_id=run_id,
        suite_id=request.suite_id,
        project_id=request.project_id,
        version_id=request.version_id,
        user_id=user_id,
        environment=request.environment,
        executor=request.executor,
        status=Status.PENDING,
        created_at=datetime.now()
    )
    
    result = repo.create(run)
    safe_commit(session)
    
    return result.to_dict()


@router.get("/runs/{run_id}", response_model=Dict[str, Any])
async def get_test_run_detail(
    run_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取测试运行详情（含执行明细），仅限本人"""
    repo = TestRunRepository(session)
    run = repo.get_by_run_id(run_id)
    if not run or run.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"测试运行不存在: {run_id}")

    execution_repo = TestExecutionRepository(session)
    data = run.to_dict()
    data["executions"] = [item.to_dict() for item in execution_repo.find_by_run(run_id)]
    return data


@router.post("/runs/{run_id}/finish", response_model=Dict[str, Any])
async def finish_test_run(
    run_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """结束测试运行：标记完成并结算耗时"""
    repo = TestRunRepository(session)
    run = repo.get_by_run_id(run_id)
    if not run or run.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"测试运行不存在: {run_id}")

    run.status = Status.COMPLETED
    run.end_time = datetime.now()
    if run.start_time:
        run.duration = (run.end_time - run.start_time).total_seconds()
    repo.update(run)
    safe_commit(session)

    return run.to_dict()


@router.post("/runs/{run_id}/import-junit", response_model=Dict[str, Any])
async def import_test_run_junit(
    run_id: str,
    file: UploadFile = File(..., description="JUnit XML 结果文件"),
    executor: Optional[str] = Form(None, description="执行人员"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """导入 JUnit XML 执行结果：按 test_id 精确匹配用例，重复用例覆盖旧记录"""
    run = TestRunRepository(session).get_by_run_id(run_id)
    if not run or run.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"测试运行不存在: {run_id}")

    content = await file.read(MAX_JUNIT_BYTES + 1)
    try:
        summary = import_junit_xml(session, user_id, run, content, executor=executor)
    except TestRunImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    safe_commit(session)
    return summary


# 测试执行接口
@router.get("/executions", response_model=List[Dict[str, Any]])
async def get_test_executions(
    test_id: Optional[str] = Query(None, description="测试用例ID"),
    run_id: Optional[str] = Query(None, description="测试运行ID"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取当前用户的测试执行记录列表"""
    repo = TestExecutionRepository(session)
    
    if test_id:
        executions = repo.find_by_test(test_id)
    elif run_id:
        executions = repo.find_by_run(run_id)
    else:
        executions = repo.find_by_user(user_id)
    
    return [execution.to_dict() for execution in executions if execution.user_id == user_id]


@router.post("/executions", response_model=Dict[str, Any])
async def create_test_execution(
    request: TestExecutionCreateRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """创建测试执行记录，并同步刷新所属运行批次的统计"""
    repo = TestExecutionRepository(session)
    test_repo = TestCaseRepository(session)
    run_repo = TestRunRepository(session)
    
    # 验证测试用例存在且属于当前用户
    test_case = test_repo.get_by_test_id(request.test_id)
    if not test_case or test_case.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"测试用例不存在: {request.test_id}")
    
    # 验证测试运行存在且属于当前用户
    run = run_repo.get_by_run_id(request.run_id)
    if not run or run.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"测试运行不存在: {request.run_id}")
    
    # 验证状态
    if request.status.lower() not in ['passed', 'failed', 'blocked']:
        raise HTTPException(status_code=400, detail="无效的状态，必须是 passed/failed/blocked")
    
    # 生成唯一的执行ID
    count = repo.count([])
    execution_id = f"TE-{str(count + 1).zfill(6)}"
    
    execution = TestExecutionEntity(
        execution_id=execution_id,
        test_id=request.test_id,
        run_id=request.run_id,
        user_id=user_id,
        status=request.status.lower(),
        actual_result=request.actual_result,
        error_message=request.error_message,
        screenshot_path=request.screenshot_path,
        execution_time=request.execution_time,
        executor=request.executor,
        executed_at=datetime.now()
    )
    
    result = repo.create(execution)

    # 同步运行批次统计
    recalculate_run_stats(session, run)

    safe_commit(session)
    
    return result.to_dict()


# ==================== 用户隔离测试用例库接口 ====================

# 辅助函数
def _generate_test_id(session: Session) -> str:
    """生成唯一的测试用例ID - 基于当前最大编号递增（包含软删除记录）"""
    # 查询所有LIB-开头test_id（含软删除），在Python中找最大编号
    all_ids = session.query(TestCaseEntity.test_id).filter(
        TestCaseEntity.test_id.like('LIB-%')
    ).all()
    max_num = 0
    for (tid,) in all_ids:
        try:
            num = int(tid.replace('LIB-', ''))
            if num > max_num:
                max_num = num
        except ValueError:
            pass
    return f"LIB-{str(max_num + 1).zfill(6)}"


def _renumber_all_user_cases(session: Session, user_id: str) -> int:
    """
    对当前用户的所有测试用例进行全局编号重排
    
    按 created_at 升序重新编号，确保连续无中断。
    同时更新所有关联表（审计日志、执行记录、套件关系）中的 test_id 引用。
    
    使用两步重命名策略避免唯一索引冲突：
    1. 先将所有记录重命名为唯一临时ID（LIB-TMP-{timestamp}-{idx}）
    2. 再重命名为全局唯一的最终ID（基于全局最大编号递增）
    
    Returns:
        重排的用例数量
    """
    import time
    ts = str(int(time.time() * 1000))
    
    # 获取用户所有未删除的用例，按创建时间排序
    all_cases = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False
        )
    ).order_by(TestCaseEntity.created_at.asc()).all()
    
    if not all_cases:
        return 0
    
    # 查找全局最大编号（含所有用户、含软删除），确定起始编号
    # 使用独立连接读取已提交数据，避免同一事务内未提交变更导致记录不可见
    engine = session.get_bind()
    with engine.connect() as conn:
        result = conn.execute(text("SELECT test_id FROM test_cases WHERE test_id LIKE 'LIB-%'"))
        all_global_ids = result.fetchall()
    
    max_num = 0
    for (tid,) in all_global_ids:
        try:
            num = int(tid.replace('LIB-', ''))
            if num > max_num:
                max_num = num
        except ValueError:
            pass
    
    # 构建 old_id → temp_id → final_id 映射
    old_to_temp = {}
    temp_to_final = {}
    for idx, case in enumerate(all_cases, start=1):
        temp_id = f"LIB-TMP-{ts}-{str(idx).zfill(6)}"  # 全局唯一临时ID
        final_id = f"LIB-{str(max_num + idx).zfill(6)}"
        if case.test_id != final_id:
            old_to_temp[case.test_id] = temp_id
            temp_to_final[temp_id] = final_id
    
    if not old_to_temp:
        return 0
    
    # 获取数据库方言
    engine = session.get_bind()
    dialect_name = engine.dialect.name
    
    # 临时禁用外键检查
    if dialect_name == 'mysql':
        session.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
    elif dialect_name == 'sqlite':
        session.execute(text("PRAGMA foreign_keys = OFF"))
    
    try:
        now = datetime.now()
        
        # 第一步：重命名为唯一临时ID
        for old_id, temp_id in old_to_temp.items():
            session.execute(
                text("UPDATE test_cases SET test_id = :new_id, updated_at = :now WHERE test_id = :old_id AND user_id = :uid"),
                {"new_id": temp_id, "old_id": old_id, "now": now, "uid": user_id}
            )
            for table in ["test_case_audits", "test_case_versions", "suite_case_relations", "test_executions"]:
                session.execute(
                    text(f"UPDATE {table} SET test_id = :new_id WHERE test_id = :old_id"),
                    {"new_id": temp_id, "old_id": old_id}
                )
        
        # 第二步：重命名为全局唯一最终ID
        for temp_id, final_id in temp_to_final.items():
            session.execute(
                text("UPDATE test_cases SET test_id = :new_id, updated_at = :now WHERE test_id = :old_id AND user_id = :uid"),
                {"new_id": final_id, "old_id": temp_id, "now": now, "uid": user_id}
            )
            for table in ["test_case_audits", "test_case_versions", "suite_case_relations", "test_executions"]:
                session.execute(
                    text(f"UPDATE {table} SET test_id = :new_id WHERE test_id = :old_id"),
                    {"new_id": final_id, "old_id": temp_id}
                )
    finally:
        if dialect_name == 'mysql':
            session.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        elif dialect_name == 'sqlite':
            session.execute(text("PRAGMA foreign_keys = ON"))
    
    return len(old_to_temp)


def _invalidate_library_cache(user_id: str):
    """清除用户测试用例库缓存"""
    try:
        get_redis().delete_pattern(f"testcase:user:{user_id}:*")
    except Exception as e:
        logger.warning(f"清除缓存失败: {str(e)}")


def _get_client_ip(request: Request) -> str:
    """获取客户端IP地址"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get("/library", response_model=LibraryTestCaseListResponse)
async def get_library_test_cases(
    request: Request,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页大小"),
    project_id: Optional[str] = Query(None, description="项目ID过滤"),
    version_id: Optional[str] = Query(None, description="版本ID过滤"),
    needs_review: Optional[bool] = Query(None, description="只看待复核"),
    module: Optional[str] = Query(None, description="模块过滤"),
    test_type: Optional[str] = Query(None, description="测试类型过滤"),
    priority: Optional[str] = Query(None, description="优先级过滤"),
    status: Optional[str] = Query(None, description="状态过滤"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """
    获取当前用户的测试用例库列表

    支持分页、多条件过滤和关键词搜索。
    仅返回当前用户创建且未删除的测试用例。
    """
    # 构建查询
    query = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False
        )
    )

    # 应用过滤条件
    if project_id:
        query = query.filter(TestCaseEntity.project_id == project_id)
    if version_id:
        query = query.filter(TestCaseEntity.version_id == version_id)
    if needs_review is not None:
        query = query.filter(TestCaseEntity.needs_update == needs_review)
    if module:
        query = query.filter(TestCaseEntity.module == module)
    if test_type:
        try:
            type_enum = TestCaseType(test_type)
            query = query.filter(TestCaseEntity.test_type == type_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试类型: {test_type}")
    if priority:
        try:
            priority_enum = Priority(priority)
            query = query.filter(TestCaseEntity.priority == priority_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的优先级: {priority}")
    if status:
        try:
            status_enum = TestCaseStatus(status)
            query = query.filter(TestCaseEntity.status == status_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {status}")
    if keyword:
        query = query.filter(
            or_(
                TestCaseEntity.title.like(f"%{keyword}%"),
                TestCaseEntity.description.like(f"%{keyword}%"),
                TestCaseEntity.test_id.like(f"%{keyword}%"),
                TestCaseEntity.module.like(f"%{keyword}%")
            )
        )

    # 统计总数
    total = query.count()

    # 分页
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    offset = (page - 1) * page_size
    items = query.order_by(TestCaseEntity.test_id.asc()).offset(offset).limit(page_size).all()

    return {
        "items": [item.to_dict() for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages
    }


@router.post("/library", response_model=Dict[str, Any])
async def create_library_test_case(
    request: Request,
    req: LibraryTestCaseCreateRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    创建当前用户的测试用例

    自动分配user_id，生成test_id（如未提供）。
    """
    repo = TestCaseRepository(session)
    audit_service = AuditService(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    # 生成或使用提供的test_id
    test_id = req.test_id
    if not test_id:
        test_id = _generate_test_id(session)
    else:
        # 检查test_id是否已存在
        existing = repo.get_by_test_id(test_id)
        if existing:
            raise HTTPException(status_code=409, detail=f"测试用例ID已存在: {test_id}")

    # 验证枚举值
    try:
        test_type_enum = TestCaseType(req.test_type) if req.test_type else TestCaseType.UI
        test_method_enum = TestMethod(req.test_method) if req.test_method else TestMethod.EQUIVALENCE_CLASS
        priority_enum = Priority(req.priority) if req.priority else Priority.P2
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 创建实体（带重试，兼容SQLite并发写入）
    max_retries = 5
    last_error = None
    for attempt in range(max_retries):
        try:
            case = TestCaseEntity(
                test_id=test_id,
                title=req.title,
                description=req.description,
                test_type=test_type_enum,
                test_method=test_method_enum,
                requirement_id=req.requirement_id,
                project_id=req.project_id,
                module=req.module,
                priority=priority_enum,
                status=TestCaseStatus.GENERATED,
                user_id=user_id,
                preconditions=req._normalize_preconditions(),
                steps=req._normalize_steps(),
                postconditions=req.postconditions,
                test_data=req._normalize_test_data(),
                expected_result=req.expected_result,
                is_automated=req.is_automated or False,
                automation_code=req.automation_code,
                author=req.author or username,
                reviewer=req.reviewer,
                tags=req.tags,
                version=1,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            result = repo.create(case)
            safe_commit(session)
            break
        except OperationalError as e:
            session.rollback()
            if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                logger.warning(f"创建测试用例写入冲突，重试 {attempt + 1}/{max_retries}")
                time.sleep(0.2 * (attempt + 1))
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
        raise RuntimeError("创建测试用例失败，已达到最大重试次数")

    # 审计日志已由 TestCaseRepository.create() 自动记录，无需重复记录

    # 清除缓存
    _invalidate_library_cache(user_id)

    # 记录初始版本快照
    TestCaseVersionService(session).record(result, "create", username)
    safe_commit(session)

    logger.info(f"用户 {user_id} 创建测试用例: {test_id}")
    return result.to_dict()


@router.put("/library/{case_id}", response_model=Dict[str, Any])
async def update_library_test_case(
    case_id: int,
    request: Request,
    req: LibraryTestCaseUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    更新当前用户的测试用例

    实现乐观锁：检查version字段匹配，不匹配返回409 Conflict。
    更新成功后version += 1。
    """
    audit_service = AuditService(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    # 查找测试用例（必须属于当前用户且未删除）
    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False
        )
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在或无权访问")

    # 乐观锁检查
    if req.version is not None:
        if req.version != case.version:
            raise HTTPException(
                status_code=409,
                detail=f"版本冲突：当前版本为 {case.version}，您的版本为 {req.version}。请刷新后重试。"
            )

    # 保存旧数据用于审计
    old_data = case.to_dict()

    # 更新字段
    updated = False
    if req.title is not None:
        case.title = req.title
        updated = True
    if req.description is not None:
        case.description = req.description
        updated = True
    if req.test_type is not None:
        try:
            case.test_type = TestCaseType(req.test_type)
            updated = True
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试类型: {req.test_type}")
    if req.test_method is not None:
        try:
            case.test_method = TestMethod(req.test_method)
            updated = True
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试方法: {req.test_method}")
    if req.requirement_id is not None:
        case.requirement_id = req.requirement_id
        updated = True
    if req.project_id is not None:
        case.project_id = req.project_id
        updated = True
    if req.module is not None:
        case.module = req.module
        updated = True
    if req.priority is not None:
        try:
            case.priority = Priority(req.priority)
            updated = True
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的优先级: {req.priority}")
    if req.status is not None:
        try:
            case.status = TestCaseStatus(req.status)
            updated = True
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {req.status}")
    if req.preconditions is not None:
        normalized = req._normalize_preconditions()
        if normalized is not None:
            case.preconditions = normalized
            updated = True
    normalized_steps = req._normalize_steps()
    if normalized_steps is not None:
        case.steps = normalized_steps
        updated = True
    if req.postconditions is not None:
        case.postconditions = req.postconditions
        updated = True
    if req.test_data is not None:
        normalized = req._normalize_test_data()
        if normalized is not None:
            case.test_data = normalized
            updated = True
    if req.expected_result is not None:
        case.expected_result = req.expected_result
        updated = True
    if req.is_automated is not None:
        case.is_automated = req.is_automated
        updated = True
    if req.automation_code is not None:
        case.automation_code = req.automation_code
        updated = True
    if req.author is not None:
        case.author = req.author
        updated = True
    if req.reviewer is not None:
        case.reviewer = req.reviewer
        updated = True
    if req.tags is not None:
        case.tags = req.tags
        updated = True

    if not updated:
        return case.to_dict()

    # 更新版本号和时间戳
    case.version = case.version + 1
    case.updated_at = datetime.now()

    session.flush()

    # 记录版本快照
    TestCaseVersionService(session).record(case, "update", username)

    # 记录审计日志
    new_data = case.to_dict()
    audit_service.log_update(
        test_id=case.test_id,
        user_id=user_id,
        username=username,
        ip_address=ip_address,
        old_data=old_data,
        new_data=new_data
    )

    safe_commit(session)

    # 清除缓存
    _invalidate_library_cache(user_id)

    logger.info(f"用户 {user_id} 更新测试用例: {case.test_id}, version={case.version}")
    return case.to_dict()


@router.get("/library/stats", response_model=LibraryTestCaseStatsResponse)
async def get_library_test_case_stats(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """
    获取当前用户的测试用例库统计信息

    按类型、优先级、状态、模块分组统计。
    """
    from sqlalchemy import func

    # 按类型统计
    by_type_result = (
        session.query(TestCaseEntity.test_type, func.count(TestCaseEntity.id))
        .filter(
            and_(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            )
        )
        .group_by(TestCaseEntity.test_type)
        .all()
    )
    by_type = {str(row[0].value) if hasattr(row[0], 'value') else str(row[0]): row[1] for row in by_type_result}

    # 按优先级统计
    by_priority_result = (
        session.query(TestCaseEntity.priority, func.count(TestCaseEntity.id))
        .filter(
            and_(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            )
        )
        .group_by(TestCaseEntity.priority)
        .all()
    )
    by_priority = {str(row[0].value) if hasattr(row[0], 'value') else str(row[0]): row[1] for row in by_priority_result}

    # 按状态统计
    by_status_result = (
        session.query(TestCaseEntity.status, func.count(TestCaseEntity.id))
        .filter(
            and_(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            )
        )
        .group_by(TestCaseEntity.status)
        .all()
    )
    by_status = {str(row[0].value) if hasattr(row[0], 'value') else str(row[0]): row[1] for row in by_status_result}

    # 按模块统计
    by_module_result = (
        session.query(TestCaseEntity.module, func.count(TestCaseEntity.id))
        .filter(
            and_(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            )
        )
        .group_by(TestCaseEntity.module)
        .all()
    )
    by_module = {row[0] or "未分类": row[1] for row in by_module_result}

    # 总数
    total = (
        session.query(func.count(TestCaseEntity.id))
        .filter(
            and_(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            )
        )
        .scalar() or 0
    )

    return {
        "by_type": by_type,
        "by_priority": by_priority,
        "by_status": by_status,
        "by_module": by_module,
        "total": total
    }


@router.get("/library/{case_id}", response_model=Dict[str, Any])
async def get_library_test_case(
    case_id: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """
    获取当前用户的单个测试用例

    必须验证所有权（user_id匹配）。
    """
    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False
        )
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在")

    return case.to_dict()


@router.delete("/library/{case_id}", response_model=Dict[str, bool])
async def delete_library_test_case(
    case_id: int,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    软删除当前用户的测试用例

    必须验证所有权（user_id匹配）。
    """
    audit_service = AuditService(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False
        )
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在或无权访问")

    # 软删除
    case.is_deleted = True
    case.deleted_at = datetime.now()
    case.updated_at = datetime.now()

    session.flush()

    # 记录删除前快照
    TestCaseVersionService(session).record(case, "delete", username)

    # 记录审计日志
    audit_service.log_delete(
        test_id=case.test_id,
        user_id=user_id,
        username=username,
        ip_address=ip_address
    )

    safe_commit(session)

    # 清除缓存
    _invalidate_library_cache(user_id)

    logger.info(f"用户 {user_id} 删除测试用例: {case.test_id}")
    return {"success": True}


@router.delete("/library/{case_id}/hard", response_model=Dict[str, Any])
async def hard_delete_library_test_case(
    case_id: int,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    彻底删除测试用例及所有关联数据，并全局重新编排剩余用例编号

    删除内容包括：
    - 测试用例本身
    - 关联的审计日志
    - 关联的执行记录
    - 关联的套件关系
    - 全局重排当前用户所有剩余用例的 test_id（按创建时间升序，确保 LIB-000001 起连续递增）
    """
    # 验证所有权
    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id
        )
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在或无权访问")

    deleted_test_id = case.test_id

    try:
        # 1. 删除关联的审计日志
        session.query(TestCaseAuditEntity).filter(
            TestCaseAuditEntity.test_id == deleted_test_id
        ).delete(synchronize_session=False)

        # 1.1 删除关联的版本快照
        session.query(TestCaseVersionEntity).filter(
            TestCaseVersionEntity.test_id == deleted_test_id
        ).delete(synchronize_session=False)

        # 2. 删除关联的执行记录
        session.query(TestExecutionEntity).filter(
            TestExecutionEntity.test_id == deleted_test_id
        ).delete(synchronize_session=False)

        # 3. 删除关联的套件关系
        from data.entities.testcase_entity import SuiteCaseRelation
        session.query(SuiteCaseRelation).filter(
            SuiteCaseRelation.test_id == deleted_test_id
        ).delete(synchronize_session=False)

        # 4. 彻底删除测试用例
        session.delete(case)
        session.flush()

        # 5. 全局重排当前用户所有剩余用例编号
        reordered = _renumber_all_user_cases(session, user_id)

        safe_commit(session)

        # 清除缓存
        _invalidate_library_cache(user_id)

        logger.info(
            f"用户 {user_id} 彻底删除测试用例: {deleted_test_id}，"
            f"全局重排 {reordered} 个用例编号"
        )
        return {
            "success": True,
            "deleted_test_id": deleted_test_id,
            "reordered_count": reordered
        }

    except Exception as e:
        session.rollback()
        logger.error(f"彻底删除测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@router.post("/library/batch", response_model=Dict[str, Any])
async def batch_create_library_test_cases(
    request: Request,
    req: BatchTestCaseCreateRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    批量创建或更新测试用例（upsert）

    如果 test_id 已存在且属于当前用户，则更新；否则创建新用例。
    所有操作在一个事务中完成。
    """
    if not req.cases:
        raise HTTPException(status_code=400, detail="测试用例列表不能为空")

    repo = TestCaseRepository(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    created = []
    updated = []
    failed = []

    try:
        for i, case_req in enumerate(req.cases):
            try:
                test_id = case_req.test_id or _generate_test_id(session)

                # 验证枚举值
                test_type_enum = TestCaseType(case_req.test_type) if case_req.test_type else TestCaseType.UI
                test_method_enum = TestMethod(case_req.test_method) if case_req.test_method else TestMethod.EQUIVALENCE_CLASS
                priority_enum = Priority(case_req.priority) if case_req.priority else Priority.P2

                # 检查是否已存在属于当前用户的同 test_id 用例
                existing = session.query(TestCaseEntity).filter(
                    and_(
                        TestCaseEntity.test_id == test_id,
                        TestCaseEntity.user_id == user_id,
                        TestCaseEntity.is_deleted == False
                    )
                ).first()

                if existing:
                    # 更新已有用例
                    existing.title = case_req.title
                    existing.description = case_req.description
                    existing.test_type = test_type_enum
                    existing.test_method = test_method_enum
                    existing.requirement_id = case_req.requirement_id
                    existing.project_id = case_req.project_id
                    existing.module = case_req.module
                    existing.priority = priority_enum
                    existing.preconditions = case_req._normalize_preconditions()
                    existing.steps = case_req._normalize_steps()
                    existing.postconditions = case_req.postconditions
                    existing.test_data = case_req._normalize_test_data()
                    existing.expected_result = case_req.expected_result
                    existing.is_automated = case_req.is_automated or False
                    existing.automation_code = case_req.automation_code
                    existing.author = case_req.author or username
                    existing.reviewer = case_req.reviewer
                    existing.tags = case_req.tags
                    existing.version = (existing.version or 0) + 1
                    existing.updated_at = datetime.now()
                    session.flush()
                    updated.append(existing.to_dict())
                else:
                    # 创建新用例
                    case = TestCaseEntity(
                        test_id=test_id,
                        title=case_req.title,
                        description=case_req.description,
                        test_type=test_type_enum,
                        test_method=test_method_enum,
                        requirement_id=case_req.requirement_id,
                        project_id=case_req.project_id,
                        module=case_req.module,
                        priority=priority_enum,
                        status=TestCaseStatus.GENERATED,
                        user_id=user_id,
                        preconditions=case_req._normalize_preconditions(),
                        steps=case_req._normalize_steps(),
                        postconditions=case_req.postconditions,
                        test_data=case_req._normalize_test_data(),
                        expected_result=case_req.expected_result,
                        is_automated=case_req.is_automated or False,
                        automation_code=case_req.automation_code,
                        author=case_req.author or username,
                        reviewer=case_req.reviewer,
                        tags=case_req.tags,
                        version=1,
                        created_at=datetime.now(),
                        updated_at=datetime.now()
                    )

                    result = repo.create(case)
                    session.flush()
                    created.append(result.to_dict())

            except ValueError as e:
                failed.append({"index": i, "error": str(e)})
            except Exception as e:
                session.rollback()
                raise HTTPException(status_code=500, detail=f"批量处理第{i+1}条失败: {str(e)}")

        safe_commit(session)

        _invalidate_library_cache(user_id)

        logger.info(f"用户 {user_id} 批量处理: 创建 {len(created)} 个, 更新 {len(updated)} 个测试用例")
        return {
            "success": True,
            "created_count": len(created),
            "updated_count": len(updated),
            "failed_count": len(failed),
            "created": created,
            "updated": updated,
            "failed": failed
        }

    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.error(f"批量处理测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"批量创建失败: {str(e)}")


@router.put("/library/batch/update", response_model=Dict[str, Any])
async def batch_update_library_test_cases(
    request: Request,
    req: BatchTestCaseUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    批量更新测试用例

    所有操作在一个事务中完成。
    """
    if not req.cases:
        raise HTTPException(status_code=400, detail="更新列表不能为空")

    audit_service = AuditService(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    updated = []
    failed = []

    try:
        for item in req.cases:
            case_id = item.get("id")
            if not case_id:
                failed.append({"error": "缺少id字段"})
                continue

            case = session.query(TestCaseEntity).filter(
                and_(
                    TestCaseEntity.id == case_id,
                    TestCaseEntity.user_id == user_id,
                    TestCaseEntity.is_deleted == False
                )
            ).first()

            if not case:
                failed.append({"id": case_id, "error": "测试用例不存在或无权访问"})
                continue

            old_data = case.to_dict()

            # 更新可更新字段
            updatable_fields = [
                'title', 'description', 'requirement_id', 'project_id', 'module',
                'preconditions', 'steps', 'postconditions', 'test_data',
                'expected_result', 'is_automated', 'automation_code', 'author',
                'reviewer', 'tags'
            ]

            for field in updatable_fields:
                if field in item and item[field] is not None:
                    setattr(case, field, item[field])

            # 处理枚举字段
            if 'test_type' in item and item['test_type'] is not None:
                try:
                    case.test_type = TestCaseType(item['test_type'])
                except ValueError:
                    failed.append({"id": case_id, "error": f"无效的测试类型: {item['test_type']}"})
                    continue

            if 'test_method' in item and item['test_method'] is not None:
                try:
                    case.test_method = TestMethod(item['test_method'])
                except ValueError:
                    failed.append({"id": case_id, "error": f"无效的测试方法: {item['test_method']}"})
                    continue

            if 'priority' in item and item['priority'] is not None:
                try:
                    case.priority = Priority(item['priority'])
                except ValueError:
                    failed.append({"id": case_id, "error": f"无效的优先级: {item['priority']}"})
                    continue

            if 'status' in item and item['status'] is not None:
                try:
                    case.status = TestCaseStatus(item['status'])
                except ValueError:
                    failed.append({"id": case_id, "error": f"无效的状态: {item['status']}"})
                    continue

            case.version = case.version + 1
            case.updated_at = datetime.now()

            session.flush()

            new_data = case.to_dict()
            audit_service.log_update(
                test_id=case.test_id,
                user_id=user_id,
                username=username,
                ip_address=ip_address,
                old_data=old_data,
                new_data=new_data
            )

            updated.append(case.to_dict())

        safe_commit(session)

        _invalidate_library_cache(user_id)

        logger.info(f"用户 {user_id} 批量更新 {len(updated)} 个测试用例")
        return {
            "success": True,
            "updated_count": len(updated),
            "failed_count": len(failed),
            "updated": updated,
            "failed": failed
        }

    except Exception as e:
        session.rollback()
        logger.error(f"批量更新测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"批量更新失败: {str(e)}")


@router.delete("/library/batch/delete", response_model=Dict[str, Any])
async def batch_delete_library_test_cases(
    request: Request,
    req: BatchDeleteRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    批量软删除测试用例

    所有操作在一个事务中完成。仅删除属于当前用户的测试用例。
    """
    if not req.ids:
        raise HTTPException(status_code=400, detail="ID列表不能为空")

    audit_service = AuditService(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    try:
        cases = session.query(TestCaseEntity).filter(
            and_(
                TestCaseEntity.id.in_(req.ids),
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False
            )
        ).all()

        if not cases:
            raise HTTPException(status_code=404, detail="未找到符合条件的测试用例")

        deleted_count = 0
        deleted_ids = []
        now = datetime.now()

        for case in cases:
            case.is_deleted = True
            case.deleted_at = now
            case.updated_at = now

            audit_service.log_delete(
                test_id=case.test_id,
                user_id=user_id,
                username=username,
                ip_address=ip_address
            )

            deleted_ids.append(case.id)
            deleted_count += 1

        safe_commit(session)

        _invalidate_library_cache(user_id)

        logger.info(f"用户 {user_id} 批量删除 {deleted_count} 个测试用例")
        return {
            "success": True,
            "deleted_count": deleted_count,
            "deleted_ids": deleted_ids
        }

    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.error(f"批量删除测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"批量删除失败: {str(e)}")


@router.post("/library/batch/hard-delete", response_model=Dict[str, Any])
async def batch_hard_delete_library_test_cases(
    request: Request,
    req: BatchDeleteRequest,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    批量彻底删除测试用例及所有关联数据，并全局重新编排剩余用例编号

    一次性删除多个用例，最后统一重排所有剩余用例编号。
    仅处理属于当前用户的测试用例。
    """
    if not req.ids:
        raise HTTPException(status_code=400, detail="ID列表不能为空")

    try:
        cases = session.query(TestCaseEntity).filter(
            and_(
                TestCaseEntity.id.in_(req.ids),
                TestCaseEntity.user_id == user_id
            )
        ).all()

        if not cases:
            raise HTTPException(status_code=404, detail="未找到符合条件的测试用例")

        deleted_test_ids = [c.test_id for c in cases]
        deleted_count = 0

        for case in cases:
            # 删除关联的审计日志
            session.query(TestCaseAuditEntity).filter(
                TestCaseAuditEntity.test_id == case.test_id
            ).delete(synchronize_session=False)

            # 删除关联的执行记录
            session.query(TestExecutionEntity).filter(
                TestExecutionEntity.test_id == case.test_id
            ).delete(synchronize_session=False)

            # 删除关联的套件关系
            from data.entities.testcase_entity import SuiteCaseRelation
            session.query(SuiteCaseRelation).filter(
                SuiteCaseRelation.test_id == case.test_id
            ).delete(synchronize_session=False)

            # 删除测试用例
            session.delete(case)
            deleted_count += 1

        session.flush()

        # 全局重排所有剩余用例编号
        reordered = _renumber_all_user_cases(session, user_id)

        safe_commit(session)

        _invalidate_library_cache(user_id)

        logger.info(
            f"用户 {user_id} 批量彻底删除 {deleted_count} 个测试用例: {deleted_test_ids}，"
            f"全局重排 {reordered} 个用例编号"
        )
        return {
            "success": True,
            "deleted_count": deleted_count,
            "deleted_test_ids": deleted_test_ids,
            "reordered_count": reordered
        }

    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.error(f"批量彻底删除测试用例失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"批量彻底删除失败: {str(e)}")


@router.post("/library/{case_id}/restore", response_model=Dict[str, Any])
async def restore_library_test_case(
    case_id: int,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    恢复当前用户已软删除的测试用例

    必须验证所有权（user_id匹配）。
    """
    audit_service = AuditService(session)
    ip_address = _get_client_ip(request)
    username = user_data.get('username', user_id)

    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted
        )
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="未找到已删除的测试用例或无权恢复")

    case.is_deleted = False
    case.deleted_at = None
    case.updated_at = datetime.now()

    session.flush()

    audit_service.log_restore(
        test_id=case.test_id,
        user_id=user_id,
        username=username,
        ip_address=ip_address
    )

    safe_commit(session)

    _invalidate_library_cache(user_id)

    logger.info(f"用户 {user_id} 恢复测试用例: {case.test_id}")
    return {"success": True, "test_case": case.to_dict()}


@router.get("/library/{case_id}/history", response_model=List[Dict[str, Any]])
async def get_library_test_case_history(
    case_id: int,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """
    获取测试用例的版本历史（审计记录）

    仅返回属于当前用户的测试用例的审计记录。
    """
    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False
        )
    ).first()

    if not case:
        # 也检查已删除的
        case = session.query(TestCaseEntity).filter(
            and_(
                TestCaseEntity.id == case_id,
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted
            )
        ).first()

    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在或无权访问")

    audit_service = AuditService(session)
    history = audit_service.get_audit_history(case.test_id)

    return history


def _get_user_case_or_404(session: Session, case_id: int, user_id: str) -> TestCaseEntity:
    """按主键获取当前用户的用例，不存在或越权统一 404"""
    case = session.query(TestCaseEntity).filter(
        and_(
            TestCaseEntity.id == case_id,
            TestCaseEntity.user_id == user_id
        )
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在或无权访问")
    return case


@router.get("/library/{case_id}/versions", response_model=List[Dict[str, Any]])
async def list_library_case_versions(
    case_id: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取用例版本列表（按版本号升序，不含快照内容）"""
    case = _get_user_case_or_404(session, case_id, user_id)
    return TestCaseVersionService(session).list_versions(case.test_id)


@router.get("/library/{case_id}/versions/{version}", response_model=Dict[str, Any])
async def get_library_case_version(
    case_id: int,
    version: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取指定版本的完整快照"""
    case = _get_user_case_or_404(session, case_id, user_id)
    row = TestCaseVersionService(session).get_version(case.test_id, version)
    if not row:
        raise HTTPException(status_code=404, detail=f"版本不存在: {version}")
    return row.to_dict()


@router.post("/library/{case_id}/versions/{version}/rollback", response_model=Dict[str, Any])
async def rollback_library_case_version(
    case_id: int,
    version: int,
    user_id: str = Depends(get_current_user_id),
    user_data: Dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """回滚到指定版本：恢复业务字段并生成新版本"""
    case = _get_user_case_or_404(session, case_id, user_id)
    service = TestCaseVersionService(session)
    try:
        result = service.rollback(case, version, user_data.get("username", user_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    safe_commit(session)
    _invalidate_library_cache(user_id)
    return result


# ==================== 测试用例草稿管理 API ====================

class TestCaseDraftRequest(BaseModel):
    """测试用例草稿请求"""
    test_id: Optional[str] = None
    draft_id: Optional[str] = None
    draft_data: Dict[str, Any] = Field(default_factory=dict, description="草稿数据")


class TestCaseDraftSaveRequest(BaseModel):
    """测试用例草稿保存请求"""
    draft_id: str = Field(..., description="草稿ID")
    changed_by: Optional[str] = Field(default="system", description="操作人")


@router.post("/drafts", summary="保存测试用例草稿")
async def save_test_case_draft(
    request: TestCaseDraftRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """保存测试用例草稿（不持久化到TestCaseEntity）"""
    from services.testcase_draft_service import TestCaseDraftService
    draft_service = TestCaseDraftService(session)
    result = draft_service.save_draft(
        user_id=user_id,
        draft_data=request.draft_data,
        test_id=request.test_id,
        draft_id=request.draft_id
    )
    return {"success": True, "data": result}


@router.get("/drafts", summary="获取用户所有草稿")
async def get_test_case_drafts(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取当前用户的所有测试用例草稿"""
    from services.testcase_draft_service import TestCaseDraftService
    draft_service = TestCaseDraftService(session)
    drafts = draft_service.get_drafts(user_id)
    return {"success": True, "data": drafts, "total": len(drafts)}


@router.get("/drafts/{draft_id}", summary="获取单个草稿")
async def get_test_case_draft(
    draft_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取单个测试用例草稿详情"""
    from services.testcase_draft_service import TestCaseDraftService
    draft_service = TestCaseDraftService(session)
    draft = draft_service.get_draft(draft_id, user_id)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿不存在")
    return {"success": True, "data": draft}


@router.post("/drafts/save", summary="确认保存草稿为正式用例")
async def commit_test_case_draft(
    request: TestCaseDraftSaveRequest,
    request_obj: Request,
    user_id: str = Depends(get_current_user_id),
    user_data: dict = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """确认保存：将草稿数据写入TestCaseEntity并创建审计记录"""
    from services.testcase_draft_service import TestCaseDraftService
    draft_service = TestCaseDraftService(session)
    changed_by = request.changed_by or user_data.get('username', user_id)

    try:
        result = draft_service.commit_draft(
            draft_id=request.draft_id,
            user_id=user_id,
            changed_by=changed_by
        )
        _invalidate_library_cache(user_id)
        return {"success": True, "message": "测试用例已保存", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/drafts/{draft_id}", summary="删除测试用例草稿")
async def delete_test_case_draft(
    draft_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """删除（丢弃）测试用例草稿，不修改正式用例"""
    from services.testcase_draft_service import TestCaseDraftService
    draft_service = TestCaseDraftService(session)
    success = draft_service.discard_draft(draft_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="草稿不存在")
    return {"success": True, "message": "草稿已删除"}


# 导出路由
__all__ = ["router"]
@router.get("/", response_model=List[Dict[str, Any]])
async def get_test_cases(
    project_id: Optional[str] = Query(None, description="项目ID"),
    test_type: Optional[str] = Query(None, description="测试类型"),
    priority: Optional[str] = Query(None, description="优先级"),
    keyword: Optional[str] = Query(None, description="搜索关键词"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取测试用例列表（仅返回当前用户数据）"""
    repo = TestCaseRepository(session)
    
    if keyword:
        cases = repo.search(keyword)
    elif project_id:
        cases = repo.find_by_project(project_id)
    elif test_type:
        try:
            type_enum = TestCaseType(test_type)
            cases = repo.find_by_type(type_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试类型: {test_type}")
    elif priority:
        try:
            priority_enum = Priority(priority)
            cases = repo.find_by_priority(priority_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的优先级: {priority}")
    else:
        cases = repo.get_all()
    
    return [case.to_dict() for case in cases if case.user_id == user_id]


@router.get("/{case_id}", response_model=Dict[str, Any])
async def get_test_case(
    case_id: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取单个测试用例"""
    repo = TestCaseRepository(session)
    case = repo.get_by_id(case_id)
    
    if not case or case.user_id != user_id:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    return case.to_dict()


@router.post("/", response_model=Dict[str, Any])
async def create_test_case(
    request: TestCaseCreateRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id)
):
    """创建测试用例"""
    repo = TestCaseRepository(session)
    
    # 生成唯一的测试用例ID
    count = repo.count([])
    test_id = f"TC-{str(count + 1).zfill(4)}"
    
    # 验证枚举值
    try:
        test_type_enum = TestCaseType(request.test_type)
        test_method_enum = TestMethod(request.test_method)
        priority_enum = Priority(request.priority)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # 创建实体
    case = TestCaseEntity(
        test_id=test_id,
        title=request.title,
        description=request.description,
        test_type=test_type_enum,
        test_method=test_method_enum,
        requirement_id=request.requirement_id,
        project_id=request.project_id,
        module=request.module,
        priority=priority_enum,
        status=TestCaseStatus.GENERATED,
        preconditions=request.preconditions,
        steps=request.steps,
        postconditions=request.postconditions,
        test_data=request.test_data,
        expected_result=request.expected_result,
        is_automated=request.is_automated,
        automation_code=request.automation_code,
        author=request.author,
        reviewer=request.reviewer,
        tags=request.tags,
        user_id=user_id,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )
    
    result = repo.create(case)
    safe_commit(session)

    # 记录初始版本快照
    TestCaseVersionService(session).record(result, "create", user_id)
    safe_commit(session)

    return result.to_dict()


@router.put("/{case_id}", response_model=Dict[str, Any])
async def update_test_case(
    case_id: int,
    request: TestCaseUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """更新测试用例"""
    repo = TestCaseRepository(session)
    case = repo.get_by_id(case_id)
    
    if not case or case.user_id != user_id:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    # 更新字段
    if request.title:
        case.title = request.title
    if request.description:
        case.description = request.description
    if request.test_type:
        try:
            case.test_type = TestCaseType(request.test_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试类型: {request.test_type}")
    if request.test_method:
        try:
            case.test_method = TestMethod(request.test_method)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的测试方法: {request.test_method}")
    if request.requirement_id:
        case.requirement_id = request.requirement_id
    if request.project_id:
        case.project_id = request.project_id
    if request.module:
        case.module = request.module
    if request.priority:
        try:
            case.priority = Priority(request.priority)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的优先级: {request.priority}")
    if request.status:
        try:
            case.status = TestCaseStatus(request.status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {request.status}")
    if request.preconditions is not None:
        case.preconditions = request.preconditions
    if request.steps is not None:
        case.steps = request.steps
    if request.postconditions is not None:
        case.postconditions = request.postconditions
    if request.test_data is not None:
        case.test_data = request.test_data
    if request.expected_result:
        case.expected_result = request.expected_result
    if request.case_no:
        case.case_no = request.case_no
    if request.main_function is not None:
        case.main_function = request.main_function
    if request.sub_function is not None:
        case.sub_function = request.sub_function
    if request.test_result is not None:
        case.test_result = request.test_result
    if request.is_automated is not None:
        case.is_automated = request.is_automated
    if request.automation_code:
        case.automation_code = request.automation_code
    if request.author:
        case.author = request.author
    if request.reviewer:
        case.reviewer = request.reviewer
    if request.tags is not None:
        case.tags = request.tags
    
    case.updated_at = datetime.now()
    case.version = (case.version or 1) + 1
    result = repo.update(case)
    safe_commit(session)

    # 记录更新后快照
    TestCaseVersionService(session).record(result, "update", user_id)
    safe_commit(session)

    return result.to_dict()


@router.delete("/{case_id}", response_model=Dict[str, bool])
async def delete_test_case(
    case_id: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """删除测试用例（软删除）"""
    repo = TestCaseRepository(session)
    case = repo.get_by_id(case_id)
    if not case or case.user_id != user_id:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    if not repo.delete(case_id):
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    safe_commit(session)
    return {"success": True}


@router.post("/{case_id}/restore", response_model=Dict[str, bool])
async def restore_test_case(
    case_id: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """恢复已删除的测试用例"""
    repo = TestCaseRepository(session)
    case = session.query(TestCaseEntity).filter(TestCaseEntity.id == case_id).first()
    if not case or case.user_id != user_id:
        raise HTTPException(status_code=404, detail="未找到已删除的测试用例")
    
    if not repo.restore(case_id):
        raise HTTPException(status_code=404, detail="未找到已删除的测试用例")
    
    safe_commit(session)
    return {"success": True}


