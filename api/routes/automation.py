"""自动化用例 API

路由前缀 /api/v1/automation。

注意：不能挂在 /testcases/automation 下 —— 用例库已有 `GET /testcases/{case_id}`（int），
会先匹配把 automation 当 case_id，直接 422。

两类能力：
1. 评估（只读）：给功能用例打自动化适配分，回答「哪些该自动化」；
2. 转化与维护：把选中的用例转成结构化自动化用例，支持补定位器、状态流转、源用例漂移同步。
"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.dependencies import get_current_user_id
from data.database import get_session
from services.automation_service import AutomationService, LEVEL_RANK
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/automation", tags=["自动化用例"])


class ConvertRequest(BaseModel):
    test_ids: List[str] = Field(..., min_length=1, description="要转化的功能用例编号")
    framework: str = Field("playwright-pytest", max_length=50, description="目标执行框架")
    allow_low: bool = Field(False, description="适配分偏低时是否仍允许转化")
    overwrite: bool = Field(False, description="已转化过的是否覆盖重算")


class AutomationUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=300)
    status: Optional[str] = None
    framework: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None
    variables: Optional[Dict[str, Any]] = None
    steps: Optional[List[Dict[str, Any]]] = None


@router.get("/candidates")
def list_candidates(
    project_id: Optional[str] = Query(None, description="项目ID过滤"),
    version_id: Optional[str] = Query(None, description="版本ID过滤"),
    keyword: Optional[str] = Query(None, description="标题关键词"),
    min_level: Optional[str] = Query(None, description="最低适配等级 high/medium/low"),
    include_unsuitable: bool = Query(True, description="是否包含不建议自动化的用例"),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    """评估功能用例的自动化适配度（只读，不写库）。"""
    if min_level and min_level not in LEVEL_RANK:
        raise HTTPException(status_code=400, detail=f"无效的适配等级: {min_level}")
    service = AutomationService(session)
    return service.assess_cases(
        user_id=user_id,
        project_id=project_id,
        version_id=version_id,
        keyword=keyword,
        min_level=min_level,
        include_unsuitable=include_unsuitable,
    )


@router.get("/summary")
def automation_summary(
    project_id: Optional[str] = Query(None),
    version_id: Optional[str] = Query(None),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    """候选池分级统计 + 已转化用例状态统计。"""
    return AutomationService(session).summary(user_id, project_id=project_id, version_id=version_id)


@router.post("/convert")
def convert_cases(
    payload: ConvertRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    """把选中的功能用例转化为结构化自动化用例。"""
    service = AutomationService(session)
    result = service.convert(
        user_id=user_id,
        test_ids=payload.test_ids,
        framework=payload.framework,
        allow_low=payload.allow_low,
        overwrite=payload.overwrite,
    )
    session.commit()
    return result


@router.post("/check-drift")
def check_drift(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    """扫描已转化用例：源功能用例被改过的标记为待同步。"""
    result = AutomationService(session).check_drift(user_id)
    session.commit()
    return result


@router.get("")
def list_automation_cases(
    project_id: Optional[str] = Query(None),
    version_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    items = AutomationService(session).list_cases(
        user_id, project_id=project_id, version_id=version_id, status=status
    )
    return {"items": items, "total": len(items)}


@router.get("/{auto_id}")
def get_automation_case(
    auto_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    row = AutomationService(session).get_case(user_id, auto_id)
    if row is None:
        raise HTTPException(status_code=404, detail="自动化用例不存在")
    return row.to_dict()


@router.put("/{auto_id}")
def update_automation_case(
    auto_id: str,
    payload: AutomationUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    service = AutomationService(session)
    try:
        result = service.update_case(user_id, auto_id, payload.model_dump(exclude_unset=True))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    session.commit()
    return result


@router.delete("/{auto_id}")
def delete_automation_case(
    auto_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    try:
        result = AutomationService(session).delete_case(user_id, auto_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    session.commit()
    return result


@router.post("/{auto_id}/sync")
def sync_automation_case(
    auto_id: str,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    """按源功能用例的最新内容重算步骤，尽量保留已补的定位器。"""
    try:
        result = AutomationService(session).sync_case(user_id, auto_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    session.commit()
    return result
