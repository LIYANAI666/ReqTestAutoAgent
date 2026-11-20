"""
脑图 PoC 快照接口

仅用于验证 simple-mind-map 与后端版本快照的闭环：
- GET  /api/v1/mindmaps/poc/snapshot  读取当前用户最新快照
- POST /api/v1/mindmaps/poc/snapshot  保存一个新版本（base_version 乐观锁）

正式版将迁移到 /api/v1/mindmaps/{id}/versions，本模块不接入正式业务流程。
"""
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.dependencies import get_current_user_id, get_db_session
from data.entities.mindmap_version_entity import MindMapVersionEntity
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/mindmaps/poc", tags=["脑图 PoC"])

POC_MAP_ID = "poc-map"
POC_ANALYSIS_ID = "poc-analysis"


class SaveSnapshotRequest(BaseModel):
    """保存脑图快照请求"""
    base_version: int = Field(
        default=0, ge=0, description="客户端编辑基于的版本号，0 表示首次保存"
    )
    business_tree: Optional[Dict[str, Any]] = Field(
        default=None, description="规范化业务树（node_id/node_type/children）"
    )
    render_snapshot: Optional[Dict[str, Any]] = Field(
        default=None, description="simple-mind-map 完整快照（含布局/主题/视图）"
    )
    change_summary: Optional[str] = Field(default=None, description="变更摘要")


def _to_snapshot(row: Optional[MindMapVersionEntity]) -> Dict[str, Any]:
    """把版本实体转换为前端快照结构"""
    if row is None:
        return {
            "map_id": POC_MAP_ID,
            "version_id": None,
            "version_no": 0,
            "business_tree": None,
            "render_snapshot": None,
            "change_summary": None,
            "updated_at": None,
        }
    return {
        "map_id": row.map_id,
        "version_id": row.version_id,
        "version_no": row.version_no,
        "business_tree": row.structure,
        "render_snapshot": row.map_data,
        "change_summary": row.change_summary,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _latest_version_no(session: Session, user_id: str) -> int:
    """查询当前用户在该 map 下的最大版本号"""
    value = (
        session.query(func.max(MindMapVersionEntity.version_no))
        .filter(
            MindMapVersionEntity.map_id == POC_MAP_ID,
            MindMapVersionEntity.user_id == user_id,
        )
        .scalar()
    )
    return int(value or 0)


@router.get("/snapshot")
def get_snapshot(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_db_session),
) -> Dict[str, Any]:
    """读取当前用户最新的脑图快照；无数据时返回空快照（version_no=0）"""
    row = (
        session.query(MindMapVersionEntity)
        .filter(
            MindMapVersionEntity.map_id == POC_MAP_ID,
            MindMapVersionEntity.user_id == user_id,
        )
        .order_by(MindMapVersionEntity.version_no.desc())
        .first()
    )
    return {
        "success": True,
        "message": "ok" if row else "暂无快照",
        "data": _to_snapshot(row),
    }


@router.post("/snapshot")
def save_snapshot(
    payload: SaveSnapshotRequest,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_db_session),
) -> Dict[str, Any]:
    """保存新版本快照；base_version 与后端最新版本不一致时返回 409"""
    if payload.business_tree is None and payload.render_snapshot is None:
        raise HTTPException(
            status_code=400, detail="business_tree 与 render_snapshot 不能同时为空"
        )

    current = _latest_version_no(session, user_id)
    if payload.base_version != current:
        raise HTTPException(
            status_code=409,
            detail=f"版本冲突：后端最新版本为 v{current}，请刷新后重试",
        )

    version_no = current + 1
    entity = MindMapVersionEntity(
        version_id=f"MMV-{uuid.uuid4().hex[:12].upper()}",
        map_id=POC_MAP_ID,
        analysis_id=POC_ANALYSIS_ID,
        user_id=user_id,
        version_no=version_no,
        structure=payload.business_tree,
        map_data=payload.render_snapshot,
        change_summary=payload.change_summary,
        is_confirmed=False,
        created_by=user_id,
    )
    session.add(entity)
    session.flush()
    logger.info(f"脑图 PoC 快照已保存: user={user_id} version=v{version_no}")
    return {
        "success": True,
        "message": f"已保存 v{version_no}",
        "data": _to_snapshot(entity),
    }
