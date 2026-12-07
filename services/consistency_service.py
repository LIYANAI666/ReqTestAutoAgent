"""跨板块一致性服务

链路：需求分析 → 思维导图 → 测试用例 → 测试执行

人工修改上游后，下游必须「可感知 + 可修复」，而不是静默保留过期数据：
- 分析成果被改：脑图标记 needs_sync，关联用例标记待复核（needs_update）
- 脑图被改：主/子功能重命名直接同步到用例（确定性改写，不调模型）；
  节点被删除时对应用例标记待复核；新增节点进入「未覆盖」清单
- 同步动作只重建脑图并做结构传播，不覆盖人工改过的用例正文
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from data import session_scope
from data.entities.testcase_entity import TestCaseEntity
from data.entities.workflow_entity import WorkflowAnalysisEntity, WorkflowMindMapEntity
from utils.logger import get_logger

logger = get_logger(__name__)

ANALYSIS_EDIT_REASON = "需求分析成果已被人工修改，请同步脑图并复核用例"
NODE_REMOVED_REASON = "所属功能节点已在思维导图中删除，请复核该用例"


def _flatten(root: Dict[str, Any]) -> List[Dict[str, Any]]:
    """把脑图树展平成节点列表（含父节点标签）"""
    nodes: List[Dict[str, Any]] = []

    def walk(node: Dict[str, Any], parent_label: str, grand_label: str) -> None:
        label = (node.get("label") or "").strip()
        node_type = node.get("node_type") or "test_point"
        nodes.append(
            {
                "node_id": node.get("node_id"),
                "label": label,
                "node_type": node_type,
                "parent_label": parent_label,
                "grand_label": grand_label,
            }
        )
        for child in node.get("children") or []:
            walk(child, label, parent_label)

    walk(root or {}, "", "")
    return nodes


def diff_mindmap(old_map: Optional[Dict[str, Any]], new_map: Dict[str, Any]) -> Dict[str, Any]:
    """比较两次脑图，输出重命名 / 删除 / 新增。

    优先按 node_id 判定重命名（画布内编辑会保留 node_id）；
    整体重建时 node_id 会变，退化为按「父路径 + 标签」匹配，
    此时只能识别删除与新增，不会误报重命名。
    """
    old_root = (old_map or {}).get("root_node") or {}
    new_root = (new_map or {}).get("root_node") or {}
    old_nodes = _flatten(old_root)
    new_nodes = _flatten(new_root)

    old_by_id = {n["node_id"]: n for n in old_nodes if n["node_id"]}
    new_by_id = {n["node_id"]: n for n in new_nodes if n["node_id"]}

    renamed: List[Dict[str, Any]] = []
    for node_id, old_node in old_by_id.items():
        new_node = new_by_id.get(node_id)
        if not new_node:
            continue
        if old_node["label"] and new_node["label"] and old_node["label"] != new_node["label"]:
            renamed.append(
                {
                    "level": old_node["node_type"],
                    "from": old_node["label"],
                    "to": new_node["label"],
                    "parent_label": old_node["parent_label"],
                }
            )

    def key(node: Dict[str, Any]) -> Tuple[str, str, str]:
        return (node["node_type"], node["parent_label"], node["label"])

    old_keys = {key(n) for n in old_nodes if n["node_type"] in ("main_function", "sub_function")}
    new_keys = {key(n) for n in new_nodes if n["node_type"] in ("main_function", "sub_function")}
    renamed_from = {item["from"] for item in renamed}
    renamed_to = {item["to"] for item in renamed}

    removed = [
        {"level": level, "label": label, "parent_label": parent}
        for (level, parent, label) in sorted(old_keys - new_keys)
        if label not in renamed_from
    ]
    added = [
        {"level": level, "label": label, "parent_label": parent}
        for (level, parent, label) in sorted(new_keys - old_keys)
        if label not in renamed_to
    ]

    return {"renamed": renamed, "removed": removed, "added": added}


class ConsistencyService:
    # ==================== 上游：分析被修改 ====================

    def mark_analysis_edited(self, analysis_id: str, user_id: str) -> Dict[str, Any]:
        """分析成果被人工修改后，把下游全部标记为待同步/待复核"""
        affected_cases = 0
        with session_scope() as session:
            analysis = session.query(WorkflowAnalysisEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).first()
            if not analysis:
                return {"analysis_found": False, "affected_cases": 0}

            analysis.status = "edited"
            analysis.updated_at = datetime.utcnow()

            mindmap = session.query(WorkflowMindMapEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).first()
            if mindmap:
                mindmap.needs_sync = True
                mindmap.sync_reason = ANALYSIS_EDIT_REASON

            affected_cases = (
                session.query(TestCaseEntity)
                .filter_by(analysis_id=analysis_id, user_id=user_id)
                .filter(TestCaseEntity.is_deleted.is_(False))
                .update(
                    {"needs_update": True, "update_reason": ANALYSIS_EDIT_REASON},
                    synchronize_session=False,
                )
            )

        logger.info(
            f"分析已标记为已编辑: {analysis_id}, 待复核用例={affected_cases}"
        )
        return {
            "analysis_found": True,
            "affected_cases": int(affected_cases or 0),
            "mindmap_needs_sync": True,
            "reason": ANALYSIS_EDIT_REASON,
        }

    # ==================== 下游：脑图被修改 ====================

    def propagate_mindmap_changes(
        self,
        analysis_id: str,
        user_id: str,
        old_map: Optional[Dict[str, Any]],
        new_map: Dict[str, Any],
        mark_review: bool = True,
    ) -> Dict[str, Any]:
        """把脑图的结构变更同步到用例

        - 重命名：直接改写用例的 main_function / sub_function
        - 删除节点：对应用例标记待复核（不自动删除，避免误删人工资产）
        - 新增节点：进入未覆盖清单，提示补用例
        """
        diff = diff_mindmap(old_map, new_map)
        renamed_stats: List[Dict[str, Any]] = []
        orphaned = 0
        affected = 0

        with session_scope() as session:
            for item in diff["renamed"]:
                level = item["level"]
                if level == "main_function":
                    query = session.query(TestCaseEntity).filter(
                        TestCaseEntity.analysis_id == analysis_id,
                        TestCaseEntity.user_id == user_id,
                        TestCaseEntity.is_deleted.is_(False),
                        TestCaseEntity.main_function == item["from"],
                    )
                elif level == "sub_function":
                    query = session.query(TestCaseEntity).filter(
                        TestCaseEntity.analysis_id == analysis_id,
                        TestCaseEntity.user_id == user_id,
                        TestCaseEntity.is_deleted.is_(False),
                        TestCaseEntity.sub_function == item["from"],
                    )
                    if item.get("parent_label"):
                        query = query.filter(TestCaseEntity.main_function == item["parent_label"])
                else:
                    continue

                count = query.update(
                    {("main_function" if level == "main_function" else "sub_function"): item["to"]},
                    synchronize_session=False,
                )
                affected += int(count or 0)
                renamed_stats.append({**item, "cases": int(count or 0)})

            for item in diff["removed"]:
                if item["level"] == "main_function":
                    query = session.query(TestCaseEntity).filter(
                        TestCaseEntity.analysis_id == analysis_id,
                        TestCaseEntity.user_id == user_id,
                        TestCaseEntity.is_deleted.is_(False),
                        TestCaseEntity.main_function == item["label"],
                    )
                else:
                    query = session.query(TestCaseEntity).filter(
                        TestCaseEntity.analysis_id == analysis_id,
                        TestCaseEntity.user_id == user_id,
                        TestCaseEntity.is_deleted.is_(False),
                        TestCaseEntity.sub_function == item["label"],
                    )
                    if item.get("parent_label"):
                        query = query.filter(TestCaseEntity.main_function == item["parent_label"])
                if mark_review:
                    count = query.update(
                        {"needs_update": True, "update_reason": NODE_REMOVED_REASON},
                        synchronize_session=False,
                    )
                    orphaned += int(count or 0)
                    affected += int(count or 0)

            # 脑图结构已与用例对齐，清掉「待同步」标记
            session.query(WorkflowMindMapEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).update({"needs_sync": False, "sync_reason": None}, synchronize_session=False)

        uncovered = [
            f"{item['parent_label']} / {item['label']}" if item["parent_label"] else item["label"]
            for item in diff["added"]
            if item["level"] in ("main_function", "sub_function")
        ]

        impact = {
            "renamed": renamed_stats,
            "orphaned_cases": orphaned,
            "uncovered_nodes": uncovered,
            "affected_cases": affected,
            "removed_nodes": len(diff["removed"]),
            "added_nodes": len(diff["added"]),
        }
        logger.info(
            f"脑图变更已传播: {analysis_id}, 重命名={len(renamed_stats)}, "
            f"待复核={orphaned}, 未覆盖={len(uncovered)}"
        )
        return impact

    # ==================== 同步：按分析重建脑图 ====================

    def sync_analysis_downstream(self, analysis_id: str, user_id: str) -> Dict[str, Any]:
        """按当前分析成果重建脑图，并把结构变更传播到用例。

        只重建「主功能→子功能→测试点」骨架，不覆盖用例正文；
        用例是否需要重写由用户在用例页决定。
        """
        from services.workflow_service import get_workflow_service

        service = get_workflow_service()
        old_map = service.get_mindmap(analysis_id, user_id)
        new_map = service.build_mindmap(analysis_id, user_id)
        impact = self.propagate_mindmap_changes(analysis_id, user_id, old_map, new_map)

        with session_scope() as session:
            session.query(WorkflowAnalysisEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).update({"status": "analyzed"}, synchronize_session=False)

        return {"mind_map": new_map, "impact": impact}


_service: Optional[ConsistencyService] = None


def get_consistency_service() -> ConsistencyService:
    global _service
    if _service is None:
        _service = ConsistencyService()
    return _service
