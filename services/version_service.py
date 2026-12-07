"""项目版本与版本资产服务

职责：
- 项目下的版本（迭代）增删改查
- 每个版本的需求文档 / UI 原型图上传、解析、下载、删除
- 版本概览统计（资产数、分析数、脑图数、用例数、执行批次）
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import func

from data import session_scope
from data.entities.project_entity import ProjectEntity
from data.entities.version_entity import ProjectVersionEntity, VersionAssetEntity
from data.entities.workflow_entity import WorkflowAnalysisEntity, WorkflowMindMapEntity
from data.entities.testcase_entity import TestCaseEntity, TestRunEntity
from utils.document_parser import document_parser
from utils.logger import get_logger

logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_UPLOAD_ROOT = PROJECT_ROOT / "data" / "uploads" / "versions"


def _upload_root() -> Path:
    """允许用环境变量改存储目录（测试用），默认在 data/uploads/versions"""
    custom = os.environ.get("VERSION_UPLOAD_ROOT")
    return Path(custom) if custom else _DEFAULT_UPLOAD_ROOT

IMAGE_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "bmp"}
DOC_EXTS = {"pdf", "docx", "md", "txt"}
MAX_ASSET_SIZE = 50 * 1024 * 1024


class VersionServiceError(ValueError):
    """版本服务的可预期错误（路由层转 4xx）"""


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _safe_name(name: str) -> str:
    """只保留文件名本身，阻断 ../ 之类的路径穿越"""
    return os.path.basename((name or "").replace("\\", "/")).strip() or "未命名文件"


def _guess_kind(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return "prototype" if ext in IMAGE_EXTS else "requirement"


class VersionService:
    # ==================== 版本 ====================

    def _assert_project(self, session, project_id: str, user_id: str) -> ProjectEntity:
        project = session.query(ProjectEntity).filter_by(project_id=project_id).first()
        if not project:
            raise VersionServiceError("项目不存在")
        if project.user_id != user_id:
            raise VersionServiceError("无权访问该项目")
        return project

    def create_version(
        self,
        project_id: str,
        user_id: str,
        name: str,
        code: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise VersionServiceError("版本名称不能为空")
        with session_scope() as session:
            self._assert_project(session, project_id, user_id)
            exists = (
                session.query(ProjectVersionEntity)
                .filter_by(project_id=project_id, user_id=user_id)
                .count()
            )
            max_order = (
                session.query(func.max(ProjectVersionEntity.sort_order))
                .filter_by(project_id=project_id, user_id=user_id)
                .scalar()
            )
            entity = ProjectVersionEntity(
                version_id=_new_id("PV"),
                project_id=project_id,
                name=name,
                code=(code or "").strip() or f"V1.{exists}",
                description=description,
                status="active",
                sort_order=int(max_order or 0) + 1,
                user_id=user_id,
            )
            session.add(entity)
            session.flush()
            data = entity.to_dict()
        logger.info(f"版本已创建: {data['version_id']} ({project_id}/{name})")
        return data

    def ensure_default_version(self, project_id: str, user_id: str) -> Dict[str, Any]:
        """项目还没有版本时自动建一个 V1.0，保证老入口也能落到版本上"""
        with session_scope() as session:
            self._assert_project(session, project_id, user_id)
            row = (
                session.query(ProjectVersionEntity)
                .filter_by(project_id=project_id, user_id=user_id)
                .order_by(ProjectVersionEntity.sort_order.asc(), ProjectVersionEntity.id.asc())
                .first()
            )
            if row:
                return row.to_dict()
        return self.create_version(project_id, user_id, "V1.0 首版", code="V1.0")

    def list_versions(self, project_id: str, user_id: str) -> List[Dict[str, Any]]:
        with session_scope() as session:
            self._assert_project(session, project_id, user_id)
            rows = (
                session.query(ProjectVersionEntity)
                .filter_by(project_id=project_id, user_id=user_id)
                .order_by(ProjectVersionEntity.sort_order.asc(), ProjectVersionEntity.id.asc())
                .all()
            )
            versions = [row.to_dict() for row in rows]

        if not versions:
            return []
        return self._attach_counts(versions, user_id)

    def _attach_counts(self, versions: List[Dict[str, Any]], user_id: str) -> List[Dict[str, Any]]:
        ids = [v["version_id"] for v in versions]
        with session_scope() as session:
            asset_rows = (
                session.query(VersionAssetEntity.version_id, VersionAssetEntity.kind, func.count())
                .filter(VersionAssetEntity.user_id == user_id, VersionAssetEntity.version_id.in_(ids))
                .group_by(VersionAssetEntity.version_id, VersionAssetEntity.kind)
                .all()
            )
            analysis_rows = (
                session.query(WorkflowAnalysisEntity.version_id, func.count())
                .filter(
                    WorkflowAnalysisEntity.user_id == user_id,
                    WorkflowAnalysisEntity.version_id.in_(ids),
                )
                .group_by(WorkflowAnalysisEntity.version_id)
                .all()
            )
            case_rows = (
                session.query(TestCaseEntity.version_id, func.count())
                .filter(
                    TestCaseEntity.user_id == user_id,
                    TestCaseEntity.version_id.in_(ids),
                    TestCaseEntity.is_deleted.is_(False),
                )
                .group_by(TestCaseEntity.version_id)
                .all()
            )

        asset_map: Dict[str, Dict[str, int]] = {}
        for version_id, kind, count in asset_rows:
            bucket = asset_map.setdefault(version_id, {"requirement": 0, "prototype": 0})
            bucket[kind] = int(count or 0)
        analysis_map = {vid: int(c or 0) for vid, c in analysis_rows}
        case_map = {vid: int(c or 0) for vid, c in case_rows}

        for item in versions:
            counts = asset_map.get(item["version_id"], {"requirement": 0, "prototype": 0})
            item["requirement_count"] = counts.get("requirement", 0)
            item["prototype_count"] = counts.get("prototype", 0)
            item["analysis_count"] = analysis_map.get(item["version_id"], 0)
            item["testcase_count"] = case_map.get(item["version_id"], 0)
        return versions

    def get_version(self, version_id: str, user_id: str) -> Dict[str, Any]:
        with session_scope() as session:
            row = session.query(ProjectVersionEntity).filter_by(
                version_id=version_id, user_id=user_id
            ).first()
            if not row:
                raise VersionServiceError("版本不存在")
            return row.to_dict()

    def update_version(
        self,
        version_id: str,
        user_id: str,
        name: Optional[str] = None,
        code: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Dict[str, Any]:
        with session_scope() as session:
            row = session.query(ProjectVersionEntity).filter_by(
                version_id=version_id, user_id=user_id
            ).first()
            if not row:
                raise VersionServiceError("版本不存在")
            if name is not None:
                if not name.strip():
                    raise VersionServiceError("版本名称不能为空")
                row.name = name.strip()
            if code is not None:
                row.code = code.strip()
            if description is not None:
                row.description = description
            if status is not None:
                if status not in ("active", "archived"):
                    raise VersionServiceError(f"不支持的版本状态: {status}")
                row.status = status
            row.updated_at = datetime.utcnow()
            session.flush()
            return row.to_dict()

    def delete_version(self, version_id: str, user_id: str) -> Dict[str, Any]:
        """删除版本：已有分析产物时拒绝，避免误删追溯链路"""
        with session_scope() as session:
            row = session.query(ProjectVersionEntity).filter_by(
                version_id=version_id, user_id=user_id
            ).first()
            if not row:
                raise VersionServiceError("版本不存在")
            analysis_count = (
                session.query(WorkflowAnalysisEntity)
                .filter_by(version_id=version_id, user_id=user_id)
                .count()
            )
            if analysis_count:
                raise VersionServiceError(
                    f"该版本下已有 {analysis_count} 条需求分析，不能删除；可改为归档"
                )
            assets = (
                session.query(VersionAssetEntity)
                .filter_by(version_id=version_id, user_id=user_id)
                .all()
            )
            for asset in assets:
                self._remove_file(asset.storage_path)
                session.delete(asset)
            project_id = row.project_id
            session.delete(row)
        logger.info(f"版本已删除: {version_id}")
        return {"version_id": version_id, "project_id": project_id}

    # ==================== 资产 ====================

    def add_asset(
        self,
        version_id: str,
        user_id: str,
        filename: str,
        content: bytes,
        kind: Optional[str] = None,
        summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not content:
            raise VersionServiceError("文件内容为空")
        if len(content) > MAX_ASSET_SIZE:
            raise VersionServiceError("文件超过 50MB 上限")
        safe_name = _safe_name(filename)
        ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
        if ext not in IMAGE_EXTS | DOC_EXTS:
            raise VersionServiceError(f"不支持的文件类型: {ext or '未知'}")

        kind = kind if kind in ("requirement", "prototype") else _guess_kind(safe_name)
        if kind == "prototype" and ext not in IMAGE_EXTS:
            raise VersionServiceError("UI 原型图只支持图片格式")
        if kind == "requirement" and ext in IMAGE_EXTS:
            raise VersionServiceError("需求文档不支持图片格式，请选择原型图类型")

        with session_scope() as session:
            version = session.query(ProjectVersionEntity).filter_by(
                version_id=version_id, user_id=user_id
            ).first()
            if not version:
                raise VersionServiceError("版本不存在")
            project_id = version.project_id

        asset_id = _new_id("VA")
        target_dir = _upload_root() / project_id / version_id
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"{asset_id}_{safe_name}"
        target_path.write_bytes(content)

        content_text = ""
        if kind == "requirement":
            content_text = self._extract_text(target_path, ext)

        with session_scope() as session:
            entity = VersionAssetEntity(
                asset_id=asset_id,
                project_id=project_id,
                version_id=version_id,
                kind=kind,
                file_name=safe_name,
                file_type=ext,
                file_size=len(content),
                storage_path=self._storage_ref(target_path),
                content_text=content_text,
                summary=summary,
                user_id=user_id,
            )
            session.add(entity)
            session.flush()
            data = entity.to_dict()
        logger.info(f"版本资产已上传: {asset_id} {kind}/{safe_name} -> {version_id}")
        return data

    @staticmethod
    def _storage_ref(path: Path) -> str:
        """优先存相对项目根的路径，便于整体迁移；测试目录等外部路径存绝对路径"""
        try:
            return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")
        except ValueError:
            return str(path).replace("\\", "/")

    @staticmethod
    def _extract_text(path: Path, ext: str) -> str:
        """文档解析失败不阻断上传，返回空文本并在日志留痕"""
        if ext in ("md", "txt"):
            try:
                return path.read_text(encoding="utf-8", errors="ignore")
            except OSError as exc:  # pragma: no cover - 磁盘异常
                logger.warning(f"读取文本文档失败: {exc}")
                return ""
        try:
            result = document_parser.parse(str(path), ext)
            if result.get("success"):
                return result.get("content", "") or ""
            logger.warning(f"文档解析失败 {path.name}: {result.get('error')}")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"文档解析异常 {path.name}: {exc}")
        return ""

    def list_assets(
        self, version_id: str, user_id: str, kind: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        with session_scope() as session:
            query = session.query(VersionAssetEntity).filter_by(
                version_id=version_id, user_id=user_id
            )
            if kind in ("requirement", "prototype"):
                query = query.filter(VersionAssetEntity.kind == kind)
            rows = query.order_by(VersionAssetEntity.id.asc()).all()
            return [row.to_dict() for row in rows]

    def get_asset(self, asset_id: str, user_id: str) -> Dict[str, Any]:
        with session_scope() as session:
            row = session.query(VersionAssetEntity).filter_by(
                asset_id=asset_id, user_id=user_id
            ).first()
            if not row:
                raise VersionServiceError("资产不存在")
            return row.to_dict(with_text=True)

    def asset_path(self, asset_id: str, user_id: str) -> Path:
        data = self.get_asset(asset_id, user_id)
        path = PROJECT_ROOT / (data.get("storage_path") or "")
        if not data.get("storage_path") or not path.exists():
            raise VersionServiceError("资产文件已丢失")
        return path

    def delete_asset(self, asset_id: str, user_id: str) -> Dict[str, Any]:
        with session_scope() as session:
            row = session.query(VersionAssetEntity).filter_by(
                asset_id=asset_id, user_id=user_id
            ).first()
            if not row:
                raise VersionServiceError("资产不存在")
            storage_path = row.storage_path
            version_id = row.version_id
            session.delete(row)
        self._remove_file(storage_path)
        logger.info(f"版本资产已删除: {asset_id}")
        return {"asset_id": asset_id, "version_id": version_id}

    @staticmethod
    def _remove_file(storage_path: Optional[str]) -> None:
        if not storage_path:
            return
        path = PROJECT_ROOT / storage_path
        try:
            if path.exists():
                path.unlink()
        except OSError as exc:  # pragma: no cover
            logger.warning(f"删除资产文件失败 {storage_path}: {exc}")

    # ==================== 概览 ====================

    def version_overview(self, version_id: str, user_id: str) -> Dict[str, Any]:
        version = self.get_version(version_id, user_id)
        with session_scope() as session:
            requirement_count = (
                session.query(VersionAssetEntity)
                .filter_by(version_id=version_id, user_id=user_id, kind="requirement")
                .count()
            )
            prototype_count = (
                session.query(VersionAssetEntity)
                .filter_by(version_id=version_id, user_id=user_id, kind="prototype")
                .count()
            )
            analyses = (
                session.query(WorkflowAnalysisEntity)
                .filter_by(version_id=version_id, user_id=user_id)
                .order_by(WorkflowAnalysisEntity.created_at.desc())
                .all()
            )
            analysis_ids = [a.analysis_id for a in analyses]
            mindmap_count = 0
            if analysis_ids:
                mindmap_count = (
                    session.query(WorkflowMindMapEntity)
                    .filter(
                        WorkflowMindMapEntity.user_id == user_id,
                        WorkflowMindMapEntity.analysis_id.in_(analysis_ids),
                    )
                    .count()
                )
            case_count = (
                session.query(TestCaseEntity)
                .filter_by(version_id=version_id, user_id=user_id)
                .filter(TestCaseEntity.is_deleted.is_(False))
                .count()
            )
            run_count = (
                session.query(TestRunEntity)
                .filter_by(version_id=version_id, user_id=user_id)
                .count()
            )
            # 必须在会话内取字段：session_scope 退出后实例会被 expire，
            # 再访问属性会抛 DetachedInstanceError
            analyses_payload = [
                {
                    "analysis_id": a.analysis_id,
                    "source_name": a.source_name,
                    "status": a.status,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
                for a in analyses
            ]

        return {
            "version": version,
            "counts": {
                "requirement": requirement_count,
                "prototype": prototype_count,
                "analysis": len(analyses_payload),
                "mindmap": mindmap_count,
                "testcase": case_count,
                "run": run_count,
            },
            "analyses": analyses_payload,
        }

    def version_documents_text(self, version_id: str, user_id: str) -> str:
        """把版本内所有需求文档正文拼成一段，供 AI 分析使用"""
        with session_scope() as session:
            rows = (
                session.query(VersionAssetEntity)
                .filter_by(version_id=version_id, user_id=user_id, kind="requirement")
                .order_by(VersionAssetEntity.id.asc())
                .all()
            )
            parts = []
            for row in rows:
                text = (row.content_text or "").strip()
                if text:
                    parts.append(f"【{row.file_name}】\n{text}")
        return "\n\n".join(parts)


_service: Optional[VersionService] = None


def get_version_service() -> VersionService:
    global _service
    if _service is None:
        _service = VersionService()
    return _service
