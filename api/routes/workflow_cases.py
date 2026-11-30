"""工作流测试用例 CRUD（P4-6）

范围：
- 列表筛选（主/子功能、优先级、测试点、待复核、关键词）
- 单条修改、软删除、批量软删除
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_

from api.dependencies import get_current_user_id
from core.models.base import Priority
from data import session_scope
from data.entities.testcase_entity import TestCaseEntity

router = APIRouter(prefix="/api/v1/workflow/cases", tags=["工作流-用例管理"])


class CaseUpdateRequest(BaseModel):
    title: Optional[str] = None
    preconditions: Optional[str] = None
    steps: Optional[List[str]] = None
    expected_result: Optional[str] = None
    priority: Optional[str] = None
    test_result: Optional[str] = None
    needs_review: Optional[bool] = None


class BatchDeleteRequest(BaseModel):
    ids: List[int] = Field(default_factory=list)


def _to_payload(row: TestCaseEntity) -> Dict[str, Any]:
    data = row.to_dict()
    data["needs_review"] = bool(row.needs_update)
    return data


@router.get("", summary="查询测试用例列表")
def list_cases(
    analysis_id: str = Query(default="", description="分析ID"),
    keyword: str = Query(default="", description="标题关键词"),
    priority: str = Query(default="", description="优先级"),
    test_point_id: str = Query(default="", description="测试点ID"),
    needs_review: Optional[bool] = Query(default=None, description="只看待复核"),
    include_deleted: bool = Query(default=False, description="是否包含已删除"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    user_id: str = Depends(get_current_user_id),
) -> Dict[str, Any]:
    with session_scope() as session:
        query = session.query(TestCaseEntity).filter_by(user_id=user_id)
        if analysis_id:
            query = query.filter(TestCaseEntity.analysis_id == analysis_id)
        if keyword:
            query = query.filter(or_(
                TestCaseEntity.title.like(f"%{keyword}%"),
                TestCaseEntity.case_no.like(f"%{keyword}%"),
            ))
        if priority:
            query = query.filter(TestCaseEntity.priority == priority)
        if test_point_id:
            query = query.filter(TestCaseEntity.test_point_id == test_point_id)
        if needs_review is not None:
            query = query.filter(TestCaseEntity.needs_update == needs_review)
        if not include_deleted:
            query = query.filter(TestCaseEntity.is_deleted.is_(False))

        total = query.count()
        rows = (
            query.order_by(TestCaseEntity.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [_to_payload(row) for row in rows],
        }


@router.patch("/{case_id}", summary="修改测试用例")
def update_case(
    case_id: int,
    payload: CaseUpdateRequest,
    user_id: str = Depends(get_current_user_id),
) -> Dict[str, Any]:
    with session_scope() as session:
        row = session.query(TestCaseEntity).filter_by(id=case_id, user_id=user_id).first()
        if not row or row.is_deleted:
            raise HTTPException(status_code=404, detail=f"用例不存在: {case_id}")

        data = payload.model_dump(exclude_unset=True)
        if not data:
            raise HTTPException(status_code=400, detail="没有需要修改的字段")
        if "priority" in data and data["priority"] not in ("P0", "P1", "P2", "P3"):
            raise HTTPException(status_code=400, detail="priority 只能是 P0/P1/P2/P3")
        if "needs_review" in data:
            data["needs_update"] = data.pop("needs_review")
        if "priority" in data:
            data["priority"] = Priority(data["priority"])
        if "preconditions" in data and isinstance(data["preconditions"], str):
            text = data["preconditions"].strip()
            data["preconditions"] = [text] if text else []

        for field, value in data.items():
            setattr(row, field, value)
        session.flush()
        return _to_payload(row)


@router.delete("/{case_id}", summary="删除测试用例（软删除）")
def delete_case(
    case_id: int,
    user_id: str = Depends(get_current_user_id),
) -> Dict[str, Any]:
    with session_scope() as session:
        row = session.query(TestCaseEntity).filter_by(id=case_id, user_id=user_id).first()
        if not row or row.is_deleted:
            raise HTTPException(status_code=404, detail=f"用例不存在: {case_id}")
        row.is_deleted = True
        row.deleted_at = datetime.utcnow()
        return {"id": case_id, "is_deleted": True}


@router.post("/batch-delete", summary="批量删除测试用例（软删除）")
def batch_delete_cases(
    payload: BatchDeleteRequest,
    user_id: str = Depends(get_current_user_id),
) -> Dict[str, Any]:
    if not payload.ids:
        raise HTTPException(status_code=400, detail="ids 不能为空")

    with session_scope() as session:
        updated = (
            session.query(TestCaseEntity)
            .filter(
                TestCaseEntity.id.in_(payload.ids),
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted.is_(False),
            )
            .update({"is_deleted": True, "deleted_at": datetime.utcnow()}, synchronize_session=False)
        )
        return {"requested": len(payload.ids), "deleted": updated}
