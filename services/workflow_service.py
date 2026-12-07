"""
线性测试用例生成工作流服务

流程：上传(原型图/需求文档) → 测试点梳理 → 思维导图(主功能→子功能→测试点) → 生成测试用例
与旧的三次迭代流程解耦，所有结果持久化到数据库，支持思维导图与测试用例的增删改查。
"""
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import os
import re
import uuid
import base64
import tempfile
import json

from integrations.llm import get_llm_client
from utils.document_parser import document_parser
from utils.logger import get_logger

logger = get_logger(__name__)

# 图片/文档扩展名
IMAGE_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "bmp"}
DOC_EXTS = {"pdf", "docx", "md", "txt"}

# 测试点梳理系统提示
TEST_POINT_SYSTEM_PROMPT = (
    "你是一位资深测试分析师，负责从需求文档或 UI 原型图中梳理测试点，"
    "并按『主功能 → 子功能 → 测试点』的层级进行划分。只输出 JSON。"
)

FACTS_PROMPT = """你是资深需求分析师。请基于需求摘要与测试点，抽取结构化需求事实。

需求摘要：
{summary}

已有测试点：
{points}

要求：
1. 只依据给定内容，不得编造未出现的业务规则；
2. 每个条目都标记 needs_confirmation=true（属 AI 推断，需人工确认）；
3. 只输出 JSON 对象，不要 markdown，不要多余文字。

JSON 结构：
{{
  "business_rules": [{{"text": "业务规则", "needs_confirmation": true}}],
  "pages": [{{"text": "页面/组件", "needs_confirmation": true}}],
  "interactions": [{{"text": "用户交互", "needs_confirmation": true}}],
  "constraints": [{{"text": "约束/边界条件", "needs_confirmation": true}}]
}}"""


def _is_case_well_formed(case: Dict[str, Any]) -> bool:
    """生成结果的基础质量校验：字段完整、无占位内容"""
    title = str(case.get("title") or "").strip()
    expected = str(case.get("expected_result") or "").strip()
    steps = [str(step).strip() for step in case.get("steps") or [] if str(step).strip()]
    if not title or len(title) < 4 or not expected or len(expected) < 4:
        return False
    if not steps or any(len(step) < 4 for step in steps):
        return False
    if any(re.search(r"TODO|待补充|同上|TBD", step, re.IGNORECASE) for step in steps):
        return False
    return True


def _parse_json_object(raw: str) -> Dict[str, Any]:
    """从 LLM 输出中提取 JSON 对象"""
    if not raw:
        return {}
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


class WorkflowService:
    """线性测试用例生成工作流服务"""

    def __init__(self):
        # 不在此处缓存客户端：按用户读取「AI 模型管理」中的默认配置，未配置时回退全局 .env
        pass

    @staticmethod
    def _llm_for(user_id: str):
        return get_llm_client(user_id)

    # ==================== 通用工具 ====================

    @staticmethod
    def _new_id(prefix: str) -> str:
        return f"{prefix}-{uuid.uuid4().hex[:12]}"

    @staticmethod
    def _extract_json(text: str) -> Any:
        """从 LLM 文本响应中提取 JSON 对象/数组，容忍 markdown 围栏与说明文字"""
        if not text:
            return None
        text = text.strip()

        # 去除 markdown 代码块围栏
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
            text = re.sub(r"\s*```$", "", text).strip()

        # 1. 优先直接解析整个响应
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 2. 从第一个 {/[ 到最后一个 }/] 截取（对象优先）
        for open_ch, close_ch in (("{", "}"), ("[", "]")):
            start = text.find(open_ch)
            end = text.rfind(close_ch)
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(text[start:end + 1])
                except json.JSONDecodeError:
                    continue

        # 3. 回退：正则贪婪提取
        match = re.search(r"\[[\s\S]*\]|\{[\s\S]*\}", text)
        if not match:
            return None
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            return None

    @staticmethod
    def _normalize_node(node: Dict[str, Any], parent_id: Optional[str], level: int, order: int) -> Dict[str, Any]:
        """补齐思维导图节点字段，保证前端编辑器兼容"""
        node = node or {}
        return {
            "node_id": node.get("node_id") or WorkflowService._new_id("nd"),
            "parent_id": parent_id,
            "label": node.get("label", "未命名"),
            "level": level,
            "order": order,
            "node_type": node.get("node_type", "test_point"),
            "priority": node.get("priority", "P2"),
            "test_method": node.get("test_method"),
            "description": node.get("description"),
            "risk_level": node.get("risk_level", "low"),
            "related_need_id": node.get("related_need_id"),
            "tags": node.get("tags", []),
            "is_modified": node.get("is_modified", False),
            "is_deleted": node.get("is_deleted", False),
            "children": [],
        }

    @classmethod
    def _normalize_tree(cls, node: Dict[str, Any], parent_id: Optional[str], level: int, order: int) -> Dict[str, Any]:
        """递归规范化思维导图树，补齐字段并重建 parent_id/children 层级"""
        normalized = cls._normalize_node(node, parent_id, level, order)
        raw_children = node.get("children") if isinstance(node.get("children"), list) else []
        normalized["children"] = []
        for idx, child in enumerate(raw_children, 1):
            if isinstance(child, dict):
                normalized["children"].append(cls._normalize_tree(child, normalized["node_id"], level + 1, idx))
        return normalized

    @staticmethod
    def _count_nodes(node: Dict[str, Any]) -> int:
        n = 1
        for c in node.get("children", []) or []:
            n += WorkflowService._count_nodes(c)
        return n

    def _build_mindmap_from_llm(
        self,
        analysis_id: str,
        source_name: str,
        test_points: List[Any],
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """调用 LLM 生成『主功能→子功能→测试点』思维导图树"""
        raw = json.dumps(test_points, ensure_ascii=False)
        prompt = f"""你是一位测试架构师。请基于以下测试点梳理结果，生成测试点思维导图树。

【源名称】{source_name}
【测试点数据】
{raw}

请严格按照以下层级结构输出 JSON 树（root → main_function → sub_function → test_point）：
- root：根节点，label 为源名称
- main_function：主功能（根据测试点归纳出业务主功能模块）
- sub_function：子功能（每个主功能下的子功能/子模块）
- test_point：测试点（叶子节点，具体可验证的测试点）

每个节点必须输出字段：label、node_type、priority（P0/P1/P2/P3）、description（测试点需含验收要点）。
测试点层级(level 3)即为最终叶子节点，不再有 children。

仅输出如下 JSON（不要 markdown 代码块、不要多余文字）：
{{
  "root_node": {{
    "node_type": "root",
    "label": "{source_name}",
    "children": [
      {{"node_type": "main_function", "label": "登录", "priority": "P0",
        "description": "用户登录相关功能",
        "children": [
          {{"node_type": "sub_function", "label": "账号密码登录", "priority": "P0",
            "children": [
              {{"node_type": "test_point", "label": "正确账号密码登录成功", "priority": "P0", "description": "输入正确账号密码后成功进入系统"}}
            ]
          }}
        ]
      }}
    ]
  }}
}}"""

        data = self._extract_json(self._llm_for(user_id or "").generate(prompt))
        root = (data or {}).get("root_node")
        if not root:
            return self._fallback_mindmap(analysis_id, source_name, test_points)

        root_node = self._normalize_node(root, None, 0, 0)
        root_node["node_id"] = "root"
        root_node["node_type"] = "root"
        root_node["priority"] = root_node.get("priority") or "P0"

        def build_children(raw_node: Dict[str, Any], node: Dict[str, Any], level: int) -> None:
            """按原始节点递归展开；_normalize_node 不复制 children，必须从 raw 读取"""
            for idx, child in enumerate(raw_node.get("children") or [], 1):
                normalized = self._normalize_node(child, node["node_id"], level, idx)
                build_children(child, normalized, level + 1)
                node["children"].append(normalized)

        build_children(root, root_node, 1)

        total = self._count_nodes(root_node)
        return {
            "map_id": self._new_id("MM"),
            "analysis_id": analysis_id,
            "title": f"{source_name} 测试点思维导图",
            "root_node": root_node,
            "total_nodes": total,
        }

    @staticmethod
    def _fallback_mindmap(analysis_id: str, source_name: str, test_points: List[Any]) -> Dict[str, Any]:
        """LLM 不可用时的规则降级：将测试点扁平挂到『未分类』主功能下"""
        def make_tp(idx: int, tp: Any) -> Dict[str, Any]:
            label = tp if isinstance(tp, str) else (tp.get("label") or tp.get("description") or str(tp))
            priority = "P2"
            if isinstance(tp, dict):
                priority = tp.get("priority", "P2")
            return WorkflowService._normalize_node({
                "node_id": WorkflowService._new_id("tp"),
                "label": label,
                "node_type": "test_point",
                "priority": priority,
            }, None, 3, idx)

        tps = []
        for i, tp in enumerate(test_points or [None], 1):
            tps.append(make_tp(i, tp))

        root = WorkflowService._normalize_node({
            "node_id": "root", "label": source_name or "测试点思维导图", "node_type": "root", "priority": "P0"
        }, None, 0, 0)
        main = WorkflowService._normalize_node({
            "node_id": WorkflowService._new_id("mf"), "label": "未分类功能", "node_type": "main_function", "priority": "P1"
        }, "root", 1, 1)
        sub = WorkflowService._normalize_node({
            "node_id": WorkflowService._new_id("sf"), "label": "通用测试点", "node_type": "sub_function", "priority": "P1"
        }, main["node_id"], 2, 1)
        for i, tp in enumerate(tps, 1):
            tp["parent_id"] = sub["node_id"]
            tp["level"] = 3
            tp["order"] = i
            sub["children"].append(tp)
        main["children"].append(sub)
        root["children"].append(main)
        return {
            "map_id": WorkflowService._new_id("MM"),
            "analysis_id": analysis_id,
            "title": f"{source_name} 测试点思维导图",
            "root_node": root,
            "total_nodes": WorkflowService._count_nodes(root),
        }

    # ==================== 上传与分析 ====================

    def ingest_file(
        self,
        filename: str,
        content: bytes,
        user_id: str,
        project_id: Optional[str] = None,
        requirement_id: Optional[str] = None,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext in IMAGE_EXTS:
            return self._ingest_images(
                filename, content, user_id, project_id, requirement_id, version_id
            )
        if ext in DOC_EXTS:
            return self._ingest_document(
                filename, content, user_id, ext, project_id, requirement_id, version_id
            )
        raise ValueError(f"不支持的文件类型: {ext}")

    def ingest_text(
        self,
        text: str,
        user_id: str,
        source_name: str = "需求文本",
        project_id: Optional[str] = None,
        requirement_id: Optional[str] = None,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not text or not text.strip():
            raise ValueError("需求文本为空")
        summary, test_points = self._extract_test_points_from_text(text, user_id)
        return self._persist_analysis(
            user_id, "text", source_name, summary, test_points,
            project_id, requirement_id, version_id,
        )

    def _ingest_document(
        self,
        filename: str,
        content: bytes,
        user_id: str,
        ext: str,
        project_id: Optional[str] = None,
        requirement_id: Optional[str] = None,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}") as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            result = document_parser.parse(tmp_path, ext)
            if not result.get("success"):
                raise ValueError(f"文档解析失败: {result.get('error')}")
            text = result.get("content", "")
            if not text.strip():
                raise ValueError("文档内容为空，无法分析")
            summary, test_points = self._extract_test_points_from_text(text, user_id)
            return self._persist_analysis(
                user_id, "document", filename, summary, test_points,
                project_id, requirement_id, version_id,
            )
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def _ingest_images(
        self,
        filename: str,
        content: bytes,
        user_id: str,
        project_id: Optional[str] = None,
        requirement_id: Optional[str] = None,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        mime = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
        data_uri = f"data:{mime};base64,{base64.b64encode(content).decode()}"
        prompt = """你是资深测试分析师。请分析这张 UI 原型图，梳理出可测试的功能点。
请严格按如下 JSON 输出（不要 markdown、不要多余文字）：
{
  "summary": "对该页面的简要功能描述(100字内)",
  "test_points": [
    {"label": "测试点名称", "priority": "P0/P1/P2/P3", "description": "测试点验收要点"}
  ]
}"""
        raw = self._llm_for(user_id).analyze_images(prompt, [data_uri], system_message=TEST_POINT_SYSTEM_PROMPT)
        data = self._extract_json(raw) or {}
        summary = data.get("summary", f"{filename} 原型图分析")
        test_points = data.get("test_points") or []
        if not test_points:
            test_points = [{"label": "页面加载与渲染", "priority": "P1", "description": "页面正常加载，元素完整渲染"}]
        return self._persist_analysis(
            user_id, "image", filename, summary, test_points,
            project_id, requirement_id, version_id,
        )

    def _extract_test_points_from_text(self, text: str, user_id: Optional[str] = None) -> Tuple[str, List[Any]]:
        prompt = f"""你是资深测试分析师。请阅读以下需求文档，梳理测试点并归纳主/子功能。

需求文档：
{text}

请严格按如下 JSON 输出（不要 markdown、不要多余文字）：
{{
  "summary": "需求文档摘要(150字内)",
  "test_points": [
    {{"label": "测试点名称", "priority": "P0/P1/P2/P3", "description": "该测试点的验收要点"}}
  ]
}}"""
        data = self._extract_json(self._llm_for(user_id or "").generate(prompt)) or {}
        summary = data.get("summary", "需求文档分析")
        test_points = data.get("test_points") or []
        return summary, test_points

    def _persist_analysis(
        self,
        user_id: str,
        source_type: str,
        source_name: str,
        summary: str,
        test_points: List[Any],
        project_id: Optional[str] = None,
        requirement_id: Optional[str] = None,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        from data import session_scope
        from data.entities.workflow_entity import WorkflowAnalysisEntity

        analysis_id = self._new_id("AN")
        with session_scope() as session:
            entity = WorkflowAnalysisEntity(
                id=uuid.uuid4().hex,
                analysis_id=analysis_id,
                user_id=user_id,
                source_type=source_type,
                source_name=source_name,
                project_id=project_id,
                version_id=version_id,
                requirement_id=requirement_id,
                summary=summary,
                test_points_data=test_points,
                status="analyzed",
            )
            session.add(entity)

        logger.info(f"分析记录已保存: {analysis_id}, 测试点={len(test_points)}")
        return {
            "analysis_id": analysis_id,
            "source_name": source_name,
            "source_type": source_type,
            "summary": summary,
            "test_points": test_points,
            "project_id": project_id,
            "version_id": version_id,
        }

    # ==================== 思维导图 ====================

    def build_mindmap(self, analysis_id: str, user_id: str) -> Dict[str, Any]:
        analysis = self._get_analysis(analysis_id, user_id)
        if not analysis:
            raise ValueError("未找到分析记录")

        mind_map = self._build_mindmap_from_llm(
            analysis_id,
            analysis.get("source_name", "需求"),
            # 注意：实体列名是 test_points_data，to_dict() 也用它；
            # 曾误读 test_points 导致脑图永远只有根节点（真实模型下才会暴露）
            self._analysis_test_points(analysis),
            user_id,
        )
        self._save_mindmap_entity(analysis_id, user_id, mind_map)
        return mind_map

    def save_mindmap(
        self,
        analysis_id: str,
        user_id: str,
        map_data: Dict[str, Any],
        structure: Optional[Dict[str, Any]] = None,
        change_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        root = map_data.get("root_node") if isinstance(map_data, dict) else None
        if isinstance(root, dict):
            map_data["root_node"] = self._normalize_tree(root, None, 0, 0)
            map_data["root_node"]["node_id"] = "root"
            map_data["root_node"]["node_type"] = "root"
        # 保存前的旧结构，用于把重命名/删除同步到用例
        old_map = self.get_mindmap(analysis_id, user_id)
        self._save_mindmap_entity(analysis_id, user_id, map_data)
        version = self._create_mindmap_version(
            analysis_id, user_id, map_data, structure, change_summary
        )
        from services.consistency_service import get_consistency_service

        impact = get_consistency_service().propagate_mindmap_changes(
            analysis_id, user_id, old_map, map_data
        )
        result = dict(map_data)
        result["version_id"] = version["version_id"]
        result["version_no"] = version["version_no"]
        result["impact"] = impact
        return result

    def _create_mindmap_version(
        self,
        analysis_id: str,
        user_id: str,
        map_data: Dict[str, Any],
        structure: Optional[Dict[str, Any]],
        change_summary: Optional[str],
    ) -> Dict[str, Any]:
        """每次保存追加一条不可变版本快照，保证历史可追溯"""
        from sqlalchemy import func as sa_func
        from data import session_scope
        from data.entities.mindmap_version_entity import MindMapVersionEntity

        map_id = map_data.get("map_id") or self._new_id("MM")
        with session_scope() as session:
            latest = (
                session.query(sa_func.max(MindMapVersionEntity.version_no))
                .filter(
                    MindMapVersionEntity.map_id == map_id,
                    MindMapVersionEntity.user_id == user_id,
                )
                .scalar()
            )
            version_no = int(latest or 0) + 1
            entity = MindMapVersionEntity(
                version_id=f"MMV-{uuid.uuid4().hex[:12].upper()}",
                map_id=map_id,
                analysis_id=analysis_id,
                user_id=user_id,
                version_no=version_no,
                structure=structure,
                map_data=map_data,
                change_summary=change_summary or f"保存 v{version_no}",
                is_confirmed=False,
                created_by=user_id,
            )
            session.add(entity)
            session.flush()
            return {"version_id": entity.version_id, "version_no": version_no}

    def list_mindmap_versions(self, analysis_id: str, user_id: str) -> List[Dict[str, Any]]:
        """思维导图版本列表（仅元数据，不含完整画布数据）"""
        from data import session_scope
        from data.entities.mindmap_version_entity import MindMapVersionEntity

        with session_scope() as session:
            rows = (
                session.query(
                    MindMapVersionEntity.version_id,
                    MindMapVersionEntity.version_no,
                    MindMapVersionEntity.change_summary,
                    MindMapVersionEntity.is_confirmed,
                    MindMapVersionEntity.created_at,
                )
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .order_by(MindMapVersionEntity.version_no.desc())
                .all()
            )
            return [
                {
                    "version_id": row[0],
                    "version_no": row[1],
                    "change_summary": row[2],
                    "is_confirmed": bool(row[3]),
                    "created_at": row[4].isoformat() if row[4] else None,
                }
                for row in rows
            ]

    def get_mindmap_version(self, version_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """获取单个版本的完整快照"""
        from data import session_scope
        from data.entities.mindmap_version_entity import MindMapVersionEntity

        with session_scope() as session:
            row = (
                session.query(MindMapVersionEntity)
                .filter_by(version_id=version_id, user_id=user_id)
                .first()
            )
            return row.to_dict() if row else None

    def get_mindmap(self, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        from data import session_scope
        from data.entities.workflow_entity import WorkflowMindMapEntity
        with session_scope() as session:
            row = (
                session.query(WorkflowMindMapEntity)
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .order_by(WorkflowMindMapEntity.updated_at.desc())
                .first()
            )
            return row.map_data if row else None

    def list_analyses(
        self,
        user_id: str,
        limit: int = 20,
        project_id: Optional[str] = None,
        version_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """列出当前用户的需求分析记录（可按项目/版本过滤）"""
        from sqlalchemy import func as sa_func
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        from data.entities.workflow_entity import (
            WorkflowAnalysisEntity,
            WorkflowMindMapEntity,
        )

        with session_scope() as session:
            query = session.query(WorkflowAnalysisEntity).filter(
                WorkflowAnalysisEntity.user_id == user_id
            )
            if project_id:
                query = query.filter(WorkflowAnalysisEntity.project_id == project_id)
            if version_id:
                query = query.filter(WorkflowAnalysisEntity.version_id == version_id)
            rows = (
                query.order_by(WorkflowAnalysisEntity.created_at.desc())
                .limit(max(1, min(limit, 100)))
                .all()
            )
            if not rows:
                return []

            analysis_ids = [row.analysis_id for row in rows]

            # 版本名称供前端在下拉里区分同名来源文件
            version_ids = {row.version_id for row in rows if row.version_id}
            version_names: Dict[str, str] = {}
            if version_ids:
                from data.entities.version_entity import ProjectVersionEntity

                version_names = {
                    item.version_id: item.name
                    for item in session.query(ProjectVersionEntity)
                    .filter(
                        ProjectVersionEntity.user_id == user_id,
                        ProjectVersionEntity.version_id.in_(version_ids),
                    )
                    .all()
                }

            mindmap_map = {
                item.analysis_id: item
                for item in session.query(WorkflowMindMapEntity)
                .filter(
                    WorkflowMindMapEntity.user_id == user_id,
                    WorkflowMindMapEntity.analysis_id.in_(analysis_ids),
                )
                .all()
            }

            case_counts = {
                item[0]: int(item[1] or 0)
                for item in session.query(
                    TestCaseEntity.analysis_id,
                    sa_func.count(TestCaseEntity.id),
                )
                .filter(
                    TestCaseEntity.user_id == user_id,
                    TestCaseEntity.is_deleted.is_(False),
                    TestCaseEntity.analysis_id.in_(analysis_ids),
                )
                .group_by(TestCaseEntity.analysis_id)
                .all()
            }

            return [
                {
                    "analysis_id": row.analysis_id,
                    "source_name": row.source_name,
                    "source_type": row.source_type,
                    "summary": row.summary,
                    "status": row.status,
                    "project_id": row.project_id,
                    "version_id": row.version_id,
                    "version_name": version_names.get(row.version_id) if row.version_id else None,
                    "test_point_count": len(row.test_points_data or []),
                    "has_mindmap": row.analysis_id in mindmap_map,
                    "needs_sync": bool(
                        mindmap_map[row.analysis_id].needs_sync
                    ) if row.analysis_id in mindmap_map else False,
                    "testcase_count": case_counts.get(row.analysis_id, 0),
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                    "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                }
                for row in rows
            ]

    def get_analysis_detail(self, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """获取单条分析的完整详情（含测试点、思维导图与用例数量）"""
        from sqlalchemy import func as sa_func
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        from data.entities.workflow_entity import (
            WorkflowAnalysisEntity,
            WorkflowMindMapEntity,
        )

        with session_scope() as session:
            row = (
                session.query(WorkflowAnalysisEntity)
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .first()
            )
            if not row:
                return None

            mindmap = (
                session.query(WorkflowMindMapEntity)
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .order_by(WorkflowMindMapEntity.updated_at.desc())
                .first()
            )

            case_count = (
                session.query(sa_func.count(TestCaseEntity.id))
                .filter(
                    TestCaseEntity.user_id == user_id,
                    TestCaseEntity.analysis_id == analysis_id,
                    TestCaseEntity.is_deleted.is_(False),
                )
                .scalar()
            ) or 0

            return {
                "analysis": {
                    "analysis_id": row.analysis_id,
                    "source_name": row.source_name,
                    "source_type": row.source_type,
                    "summary": row.summary,
                    "status": row.status,
                    "project_id": row.project_id,
                    "version_id": row.version_id,
                    "requirement_id": row.requirement_id,
                    "test_points": row.test_points_data or [],
                    "requirement_analysis": row.requirement_analysis or {},
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                    "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                },
                "mind_map": mindmap.map_data if mindmap else None,
                "mindmap_title": mindmap.title if mindmap else None,
                "mindmap_needs_sync": bool(mindmap.needs_sync) if mindmap else False,
                "mindmap_sync_reason": mindmap.sync_reason if mindmap else None,
                "testcase_count": int(case_count),
            }

    def _save_mindmap_entity(self, analysis_id: str, user_id: str, map_data: Dict[str, Any]) -> None:
        from data import session_scope
        from data.entities.workflow_entity import WorkflowMindMapEntity
        map_id = map_data.get("map_id") or self._new_id("MM")
        map_data["map_id"] = map_id
        map_data["analysis_id"] = analysis_id
        map_data["total_nodes"] = self._count_nodes(map_data.get("root_node", {}))

        with session_scope() as session:
            row = (
                session.query(WorkflowMindMapEntity)
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .first()
            )
            if row:
                row.map_data = map_data
                row.title = map_data.get("title")
                row.total_nodes = map_data.get("total_nodes", 0)
                row.updated_at = datetime.utcnow()
            else:
                session.add(WorkflowMindMapEntity(
                    id=uuid.uuid4().hex,
                    map_id=map_id,
                    analysis_id=analysis_id,
                    user_id=user_id,
                    title=map_data.get("title"),
                    map_data=map_data,
                    total_nodes=map_data.get("total_nodes", 0),
                ))
        logger.info(f"思维导图已保存: {analysis_id}, map_id={map_id}")

    @staticmethod
    def _analysis_test_points(analysis: Dict[str, Any]) -> List[Any]:
        """统一读取分析记录里的测试点。

        实体列名为 test_points_data（to_dict 也输出该键），历史代码多处误读
        test_points，取到 None 后静默退化为空列表——表现为脑图只剩根节点。
        """
        if not isinstance(analysis, dict):
            return []
        points = analysis.get("test_points_data")
        if points is None:
            points = analysis.get("test_points")
        return points or []

    def _get_analysis(self, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        from data import session_scope
        from data.entities.workflow_entity import WorkflowAnalysisEntity
        with session_scope() as session:
            row = session.query(WorkflowAnalysisEntity).filter_by(analysis_id=analysis_id, user_id=user_id).first()
            return row.to_dict() if row else None

    # ==================== 分析成果编辑与按版本生成 ====================

    def update_analysis(
        self,
        analysis_id: str,
        user_id: str,
        summary: Optional[str] = None,
        test_points: Optional[List[Any]] = None,
        requirement_analysis: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """人工编辑分析成果，并把下游标记为待同步/待复核"""
        from data import session_scope
        from data.entities.workflow_entity import WorkflowAnalysisEntity

        with session_scope() as session:
            row = session.query(WorkflowAnalysisEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).first()
            if not row:
                raise ValueError("未找到分析记录")
            if summary is not None:
                row.summary = summary
            if test_points is not None:
                row.test_points_data = test_points
            if requirement_analysis is not None:
                row.requirement_analysis = requirement_analysis
            row.updated_at = datetime.utcnow()

        from services.consistency_service import get_consistency_service

        impact = get_consistency_service().mark_analysis_edited(analysis_id, user_id)
        detail = self.get_analysis_detail(analysis_id, user_id) or {}
        return {"detail": detail, "impact": impact}

    def generate_from_version(
        self, project_id: str, version_id: str, user_id: str
    ) -> Dict[str, Any]:
        """按「项目 + 版本」汇总该版本的需求文档与原型图，生成 AI 需求分析"""
        from services.version_service import get_version_service

        version_service = get_version_service()
        version = version_service.get_version(version_id, user_id)
        if version["project_id"] != project_id:
            raise ValueError("版本不属于该项目")

        assets = version_service.list_assets(version_id, user_id)
        docs_text = version_service.version_documents_text(version_id, user_id)
        prototypes = [a for a in assets if a.get("kind") == "prototype"]
        if not docs_text.strip() and not prototypes:
            raise ValueError("该版本还没有需求文档或 UI 原型图，请先上传")

        summary_parts: List[str] = []
        test_points: List[Any] = []
        source_names: List[str] = []

        if docs_text.strip():
            summary, points = self._extract_test_points_from_text(docs_text, user_id)
            if summary:
                summary_parts.append(summary)
            test_points.extend(points or [])
            source_names.extend(
                a["file_name"] for a in assets if a.get("kind") == "requirement"
            )

        # 原型图逐张分析，最多 5 张，避免一次请求过大
        for asset in prototypes[:5]:
            try:
                path = version_service.asset_path(asset["asset_id"], user_id)
                content = path.read_bytes()
                mime = "image/png" if asset.get("file_type") == "png" else "image/jpeg"
                data_uri = f"data:{mime};base64,{base64.b64encode(content).decode()}"
                prompt = """你是资深测试分析师。请分析这张 UI 原型图，梳理出可测试的功能点。
请严格按如下 JSON 输出（不要 markdown、不要多余文字）：
{
  "summary": "对该页面的简要功能描述(100字内)",
  "test_points": [
    {"label": "测试点名称", "priority": "P0/P1/P2/P3", "description": "测试点验收要点"}
  ]
}"""
                raw = self._llm_for(user_id).analyze_images(
                    prompt, [data_uri], system_message=TEST_POINT_SYSTEM_PROMPT
                )
                data = self._extract_json(raw) or {}
                if data.get("summary"):
                    summary_parts.append(str(data["summary"]))
                test_points.extend(data.get("test_points") or [])
                source_names.append(asset["file_name"])
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"原型图分析失败 {asset.get('asset_id')}: {exc}")

        if not test_points:
            raise ValueError("未能从该版本的资料中提取到测试点，请检查文档内容或更换模型")

        # 去重（按 label），保留首次出现
        seen: set = set()
        deduped: List[Any] = []
        for point in test_points:
            label = (
                (point.get("label") or point.get("name") or str(point))
                if isinstance(point, dict) else str(point)
            )
            key = str(label).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(point)

        source_type = "document" if not prototypes else ("image" if not docs_text.strip() else "mixed")
        source_name = f"{version['name']} · " + (
            "、".join(source_names[:3]) if source_names else "版本资料"
        )
        summary_text = " ".join(s.strip() for s in summary_parts if s.strip())[:1500]

        result = self._persist_analysis(
            user_id,
            source_type,
            source_name,
            summary_text or f"{version['name']} 需求分析",
            deduped,
            project_id,
            None,
            version_id,
        )
        mind_map = self.build_mindmap(result["analysis_id"], user_id)
        logger.info(
            f"按版本生成分析完成: {version_id} -> {result['analysis_id']}, "
            f"测试点={len(deduped)}"
        )
        return {**result, "mind_map": mind_map, "version": version}

    # ==================== 测试用例生成 ====================

    def analyze_requirement_facts(self, analysis_id: str, user_id: str) -> Dict[str, Any]:
        """用用户模型抽取结构化需求事实（业务规则/页面/交互/约束）。

        失败或输出不可解析时返回空字典，由调用方降级为确定性事实。
        """
        from data import session_scope
        from data.entities.workflow_entity import WorkflowAnalysisEntity

        analysis = self._get_analysis(analysis_id, user_id)
        if not analysis:
            return {}

        summary = str(analysis.get("summary") or "").strip()
        test_points = self._analysis_test_points(analysis)
        if not summary and not test_points:
            return {}

        point_lines = []
        for point in test_points[:50]:
            if isinstance(point, dict):
                point_lines.append(f"- {point.get('label') or point.get('name') or point}")
            else:
                point_lines.append(f"- {point}")

        prompt = FACTS_PROMPT.format(
            summary=summary[:4000] or "（无摘要）",
            points="\n".join(point_lines) or "（无测试点）",
        )
        raw = self._llm_for(user_id).generate(prompt)
        data = _parse_json_object(raw)
        if not data:
            logger.warning(f"需求事实抽取结果不可解析: analysis={analysis_id}")
            return {}

        result: Dict[str, Any] = {}
        for key in ("business_rules", "pages", "interactions", "constraints"):
            items = data.get(key) or []
            normalized = []
            for item in items:
                if isinstance(item, str):
                    normalized.append({"text": item, "needs_confirmation": True})
                elif isinstance(item, dict):
                    item.setdefault("needs_confirmation", True)
                    normalized.append(item)
            result[key] = normalized

        with session_scope() as session:
            session.query(WorkflowAnalysisEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).update({"requirement_analysis": result})
        return result

    def generate_testcases(self, analysis_id: str, user_id: str) -> List[Dict[str, Any]]:
        analysis = self._get_analysis(analysis_id, user_id)
        if not analysis:
            raise ValueError("未找到分析记录")

        mind_map = self.get_mindmap(analysis_id, user_id)
        if not mind_map:
            raise ValueError("思维导图尚未生成，请先生成")

        # 串出功能层级与测试点
        hierarchy = self._flatten_functions(mind_map.get("root_node", {}))

        prompt = f"""你是资深测试设计工程师。请基于以下功能层级与测试点，设计测试用例。

【功能层级与测试点】
{json.dumps(hierarchy, ensure_ascii=False, indent=2)}

要求：
1. 测试用例数量由你自己根据测试点复杂度和子功能数量来判断，宁精勿滥，覆盖关键正常/异常/边界场景即可。
2. 每个测试点至少1条用例，复杂测试点可拆多条。
3. 主功能/子功能必须来自上面功能层级中对应的 main_function / sub_function 名称。
4. 用例标题、预设条件、步骤、预期结果根据需求与测试点自行拆解（步骤为可执行的操作序列）。

只输出 JSON 数组（不要 markdown、不要多余文字），每项字段如下：
{{
  "case_no": "TC-001",
  "main_function": "主功能名称",
  "sub_function": "子功能名称",
  "priority": "P0/P1/P2/P3",
  "title": "用例标题",
  "preconditions": "预设条件",
  "steps": ["步骤1", "步骤2"],
  "expected_result": "预期结果",
  "test_result": "未执行"
}}"""

        data = self._extract_json(self._llm_for(user_id).generate(prompt))
        if not isinstance(data, list) or not data:
            raise ValueError("测试用例生成失败：模型未返回有效结果，已保留原有用例")

        cases: List[Dict[str, Any]] = []
        for i, c in enumerate(data, 1):
            c = c or {}
            case_no = c.get("case_no") or f"TC-{i:03d}"
            cases.append({
                "case_no": case_no,
                "main_function": c.get("main_function", ""),
                "sub_function": c.get("sub_function", ""),
                "priority": c.get("priority", "P2"),
                "title": c.get("title", "未命名用例"),
                "preconditions": c.get("preconditions", ""),
                "steps": c.get("steps") if isinstance(c.get("steps"), list) else [],
                "expected_result": c.get("expected_result", ""),
                "test_result": c.get("test_result", "未执行"),
            })

        # 基础质量校验：字段缺失/占位内容的用例不入库
        valid_cases = [c for c in cases if _is_case_well_formed(c)]
        skipped = len(cases) - len(valid_cases)
        if skipped:
            logger.warning(f"用例基础校验未通过 {skipped} 条，已跳过: {analysis_id}")
        if not valid_cases:
            raise ValueError("测试用例均未通过基础校验，已保留原有用例")
        cases = valid_cases

        self._replace_testcases(analysis_id, user_id, cases)
        logger.info(f"测试用例生成完成: {analysis_id}, 数量={len(cases)}, 跳过={skipped}")
        return cases

    @staticmethod
    def _flatten_functions(root: Dict[str, Any]) -> List[Dict[str, Any]]:
        """把思维导图树展平为 [主功能, 子功能, 测试点列表]"""
        result = []
        for main in root.get("children", []) or []:
            subs = []
            for sub in main.get("children", []) or []:
                tps = [t.get("label") for t in (sub.get("children", []) or [])]
                subs.append({"sub_function": sub.get("label"), "test_points": tps})
            result.append({"main_function": main.get("label"), "sub_functions": subs})
        return result

    # ==================== 测试用例 CRUD ====================

    def list_testcases(self, analysis_id: str, user_id: str) -> List[Dict[str, Any]]:
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        with session_scope() as session:
            rows = (
                session.query(TestCaseEntity)
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .filter(TestCaseEntity.is_deleted.is_(False))
                .order_by(TestCaseEntity.id.asc())
                .all()
            )
            return [r.to_dict() for r in rows]

    def create_testcase(self, analysis_id: str, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        from services.testcase_persistence import persist_generated_cases

        case = self._normalize_case(data, self._max_case_no(analysis_id, user_id))
        analysis = self._get_analysis(analysis_id, user_id) or {}
        with session_scope() as session:
            persist_generated_cases(
                session,
                [case],
                analysis_id=analysis_id,
                user_id=user_id,
                project_id=analysis.get("project_id"),
                requirement_id=analysis.get("requirement_id"),
                version_id=analysis.get("version_id"),
                replace=False,
            )
            entity = session.query(TestCaseEntity).filter_by(
                test_id=f"{analysis_id[-8:]}-{case['case_no']}"
            ).first()
            return entity.to_dict() if entity else case

    def update_testcase(self, case_id: int, user_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        from services.testcase_persistence import _to_preconditions
        with session_scope() as session:
            row = session.query(TestCaseEntity).filter_by(id=case_id, user_id=user_id).first()
            if not row or row.is_deleted:
                return None
            for field in ["case_no", "main_function", "sub_function", "priority", "title",
                          "expected_result", "test_result", "module"]:
                if field in data:
                    setattr(row, field, data[field])
            if "preconditions" in data:
                row.preconditions = _to_preconditions(data["preconditions"])
            if "steps" in data:
                row.steps = data["steps"] if isinstance(data["steps"], list) else []
            row.updated_at = datetime.utcnow()
            session.flush()
            return row.to_dict()

    def delete_testcase(self, case_id: int, user_id: str) -> bool:
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        with session_scope() as session:
            row = session.query(TestCaseEntity).filter_by(id=case_id, user_id=user_id).first()
            if not row or row.is_deleted:
                return False
            row.is_deleted = True
            row.deleted_at = datetime.utcnow()
            return True

    def _replace_testcases(self, analysis_id: str, user_id: str, cases: List[Dict[str, Any]]) -> None:
        from data import session_scope
        from services.testcase_persistence import persist_generated_cases

        analysis = self._get_analysis(analysis_id, user_id) or {}
        with session_scope() as session:
            persist_generated_cases(
                session,
                cases,
                analysis_id=analysis_id,
                user_id=user_id,
                project_id=analysis.get("project_id"),
                requirement_id=analysis.get("requirement_id"),
                version_id=analysis.get("version_id"),
                replace=True,
            )

    def _max_case_no(self, analysis_id: str, user_id: str) -> int:
        from data import session_scope
        from data.entities.testcase_entity import TestCaseEntity
        with session_scope() as session:
            rows = session.query(TestCaseEntity.case_no).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).all()
        max_num = 0
        for (cn,) in rows:
            m = re.search(r"(\d+)", cn or "")
            if m:
                max_num = max(max_num, int(m.group()))
        return max_num

    def _normalize_case(self, data: Dict[str, Any], next_num: int) -> Dict[str, Any]:
        return {
            "case_no": data.get("case_no") or f"TC-{next_num + 1:03d}",
            "main_function": data.get("main_function", ""),
            "sub_function": data.get("sub_function", ""),
            "priority": data.get("priority", "P2"),
            "title": data.get("title", "未命名用例"),
            "preconditions": data.get("preconditions", ""),
            "steps": data.get("steps") if isinstance(data.get("steps"), list) else [],
            "expected_result": data.get("expected_result", ""),
            "test_result": data.get("test_result", "未执行"),
        }


# 全局服务实例
_workflow_service: Optional[WorkflowService] = None


def get_workflow_service() -> WorkflowService:
    global _workflow_service
    if _workflow_service is None:
        _workflow_service = WorkflowService()
    return _workflow_service