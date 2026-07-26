"""
思维导图生成服务

基于深度需求分析结果，自动生成测试点思维导图树形结构。
支持多层级节点的生成、编辑、版本管理，以及三次迭代的渐进式优化。
"""
from typing import Any, Dict, List, Optional, Set, Tuple
from datetime import datetime
import json
import uuid
import hashlib

from core.models.deep_analysis import (
    DeepAnalysisResult, AnalyzedNeed, MindMap, MindMapNode, NeedType
)
from integrations.llm import get_llm_client
from utils.logger import get_logger

logger = get_logger(__name__)


class MindMapService:
    """
    思维导图生成服务

    核心能力：
    1. 从需求分析结果生成测试点思维导图
    2. 支持多层级（根节点→模块→功能点→测试点→子测试点）
    3. 自动推荐每个节点的测试方法
    4. 支持用户编辑后保存和版本管理
    5. 三次迭代渐进式优化
    """

    def __init__(self):
        self._llm_client = get_llm_client()

    def generate_from_analysis(
        self,
        analysis_result: DeepAnalysisResult,
        iteration: int = 1,
        previous_mindmap: Optional[MindMap] = None,
        user_feedback: str = ""
    ) -> MindMap:
        """
        基于深度分析结果生成思维导图

        Args:
            analysis_result: 深度需求分析结果
            iteration: 当前迭代次数
            previous_mindmap: 上一轮思维导图（用于迭代优化）
            user_feedback: 用户反馈

        Returns:
            生成的思维导图
        """
        map_id = f"MM-{analysis_result.analysis_id[:8]}-V{iteration}"

        # 创建根节点
        root_node = MindMapNode(
            node_id="root",
            parent_id=None,
            label=analysis_result.source_document or "测试点思维导图",
            level=0,
            order=0,
            node_type="root",
            priority="P0",
            description=analysis_result.document_summary
        )

        # 按模块分组需求
        module_groups = self._group_by_module(analysis_result)

        # 为每个模块创建子节点
        order = 0
        for module_name, needs in module_groups.items():
            order += 1
            module_node = self._create_module_node(
                module_name, needs, root_node.node_id, order, iteration
            )
            root_node.children.append(module_node)

        # 如果没有明确的模块，按需求类型分组
        if not module_groups:
            ordered_needs = (
                analysis_result.explicit_needs +
                analysis_result.implicit_needs +
                analysis_result.boundary_conditions +
                analysis_result.exception_scenarios +
                analysis_result.non_functional_needs
            )
            for idx, need in enumerate(ordered_needs, 1):
                test_node = self._create_test_point_node(
                    need, root_node.node_id, 1, idx, iteration
                )
                root_node.children.append(test_node)

        total_nodes = self._count_nodes(root_node)

        mind_map = MindMap(
            map_id=map_id,
            analysis_id=analysis_result.analysis_id,
            title=f"测试点思维导图 - {analysis_result.source_document}",
            version=iteration,
            iteration=iteration,
            root_node=root_node,
            total_nodes=total_nodes,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        logger.info(
            f"思维导图生成完成: {map_id}, 节点数: {total_nodes}, 迭代: {iteration}"
        )
        return mind_map

    def _group_by_module(
        self, analysis_result: DeepAnalysisResult
    ) -> Dict[str, List[AnalyzedNeed]]:
        """按模块分组需求"""
        all_needs = (
            list(analysis_result.explicit_needs) +
            list(analysis_result.implicit_needs) +
            list(analysis_result.boundary_conditions) +
            list(analysis_result.exception_scenarios) +
            list(analysis_result.non_functional_needs)
        )

        module_groups: Dict[str, List[AnalyzedNeed]] = {}

        for need in all_needs:
            if need.related_modules:
                for module in need.related_modules:
                    if module not in module_groups:
                        module_groups[module] = []
                    module_groups[module].append(need)
            else:
                if "未分类" not in module_groups:
                    module_groups["未分类"] = []
                module_groups["未分类"].append(need)

        return module_groups

    def _create_module_node(
        self,
        module_name: str,
        needs: List[AnalyzedNeed],
        parent_id: str,
        order: int,
        iteration: int
    ) -> MindMapNode:
        """创建模块节点"""
        node = MindMapNode(
            node_id=f"module_{self._hash_str(module_name)}",
            parent_id=parent_id,
            label=module_name,
            level=1,
            order=order,
            node_type="module",
            priority=self._get_highest_priority(needs),
            description=f"模块包含 {len(needs)} 个测试点",
            risk_level=self._get_highest_risk(needs)
        )

        # 按需求类型分组创建子节点
        type_groups = self._group_by_need_type(needs)
        child_order = 0

        for need_type, type_needs in type_groups.items():
            child_order += 1
            type_node = self._create_type_group_node(
                need_type, type_needs, node.node_id, child_order
            )
            node.children.append(type_node)

        return node

    def _create_type_group_node(
        self,
        need_type: NeedType,
        needs: List[AnalyzedNeed],
        parent_id: str,
        order: int
    ) -> MindMapNode:
        """创建需求类型分组节点"""
        type_labels = {
            NeedType.EXPLICIT: "显性需求测试点",
            NeedType.IMPLICIT: "隐性需求测试点",
            NeedType.BOUNDARY: "边界条件测试点",
            NeedType.EXCEPTION: "异常场景测试点",
            NeedType.NON_FUNCTIONAL: "非功能性测试点",
        }

        node = MindMapNode(
            node_id=f"type_{need_type.value}_{parent_id}",
            parent_id=parent_id,
            label=type_labels.get(need_type, need_type.value),
            level=2,
            order=order,
            node_type="test_point",
            priority="P1",
            description=f"包含 {len(needs)} 个需求条目"
        )

        for idx, need in enumerate(needs, 1):
            test_node = self._create_test_point_node(
                need, node.node_id, 3, idx, 1
            )
            node.children.append(test_node)

        return node

    def _create_test_point_node(
        self,
        need: AnalyzedNeed,
        parent_id: str,
        level: int,
        order: int,
        iteration: int
    ) -> MindMapNode:
        """创建测试点节点"""
        node = MindMapNode(
            node_id=f"tp_{need.need_id}",
            parent_id=parent_id,
            label=need.description[:80],
            level=level,
            order=order,
            node_type="test_point",
            priority=need.priority,
            test_method=self._recommend_test_method(need),
            description=self._build_test_point_description(need),
            risk_level=self._map_risk_level(need.risks),
            related_need_id=need.need_id,
            tags=need.related_modules
        )

        # 为每个测试点创建子测试点
        sub_order = 0
        for test_point in need.test_points:
            sub_order += 1
            sub_node = MindMapNode(
                node_id=f"sub_{need.need_id}_{sub_order}",
                parent_id=node.node_id,
                label=test_point,
                level=level + 1,
                order=sub_order,
                node_type="sub_point",
                priority=need.priority,
                test_method=node.test_method,
                related_need_id=need.need_id
            )
            node.children.append(sub_node)

        return node

    def _recommend_test_method(self, need: AnalyzedNeed) -> str:
        """根据需求类型推荐测试方法"""
        method_map = {
            NeedType.EXPLICIT: "equivalence_class",
            NeedType.IMPLICIT: "scenario",
            NeedType.BOUNDARY: "boundary_value",
            NeedType.EXCEPTION: "cause_effect",
            NeedType.NON_FUNCTIONAL: "scenario",
        }
        return method_map.get(need.need_type, "equivalence_class")

    def _build_test_point_description(self, need: AnalyzedNeed) -> str:
        """构建测试点描述"""
        parts = []
        if need.acceptance_criteria:
            parts.append(f"验收标准: {'; '.join(need.acceptance_criteria[:3])}")
        if need.risks:
            parts.append(f"风险: {'; '.join(need.risks[:3])}")
        if need.dependencies:
            parts.append(f"依赖: {'; '.join(need.dependencies[:3])}")
        return "\n".join(parts) if parts else need.description

    def _map_risk_level(self, risks: List[str]) -> str:
        """映射风险等级"""
        if not risks:
            return "low"
        high_keywords = ["安全", "数据丢失", "崩溃", "资金", "核心"]
        medium_keywords = ["性能", "并发", "超时", "异常"]
        for risk in risks:
            if any(kw in risk for kw in high_keywords):
                return "critical"
            if any(kw in risk for kw in medium_keywords):
                return "high"
        return "medium"

    def _group_by_need_type(
        self, needs: List[AnalyzedNeed]
    ) -> Dict[NeedType, List[AnalyzedNeed]]:
        """按需求类型分组"""
        groups: Dict[NeedType, List[AnalyzedNeed]] = {}
        for need in needs:
            if need.need_type not in groups:
                groups[need.need_type] = []
            groups[need.need_type].append(need)
        return groups

    def _get_highest_priority(self, needs: List[AnalyzedNeed]) -> str:
        """获取最高优先级"""
        priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        highest = "P2"
        for need in needs:
            if priority_order.get(need.priority, 99) < priority_order.get(highest, 99):
                highest = need.priority
        return highest

    def _get_highest_risk(self, needs: List[AnalyzedNeed]) -> str:
        """获取最高风险等级"""
        risk_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        highest = "low"
        for need in needs:
            need_risk = self._map_risk_level(need.risks)
            if risk_order.get(need_risk, 99) < risk_order.get(highest, 99):
                highest = need_risk
        return highest

    def _count_nodes(self, node: MindMapNode) -> int:
        """递归计算节点总数"""
        count = 1
        for child in node.children:
            count += self._count_nodes(child)
        return count

    def _hash_str(self, s: str) -> str:
        return hashlib.md5(s.encode()).hexdigest()[:8]

    def apply_user_edits(
        self,
        original_map: MindMap,
        edited_nodes: List[Dict[str, Any]]
    ) -> MindMap:
        """
        应用用户编辑到思维导图

        Args:
            original_map: 原始思维导图
            edited_nodes: 用户编辑后的节点列表

        Returns:
            更新后的思维导图
        """
        # 构建节点ID到编辑数据的映射
        edit_map = {}
        for node_data in edited_nodes:
            node_id = node_data.get("node_id")
            if node_id:
                edit_map[node_id] = node_data

        # 递归更新节点
        self._update_node_recursive(original_map.root_node, edit_map)

        # 更新版本和统计
        original_map.version += 1
        original_map.total_nodes = self._count_nodes(original_map.root_node)
        original_map.updated_at = datetime.now()

        logger.info(f"思维导图编辑已应用: {original_map.map_id}, 版本: {original_map.version}")
        return original_map

    def _update_node_recursive(
        self, node: MindMapNode, edit_map: Dict[str, Dict[str, Any]]
    ):
        """递归更新节点"""
        if node.node_id in edit_map:
            edits = edit_map[node.node_id]
            if "label" in edits:
                node.label = edits["label"]
            if "priority" in edits:
                node.priority = edits["priority"]
            if "description" in edits:
                node.description = edits["description"]
            if "test_method" in edits:
                node.test_method = edits["test_method"]
            if "risk_level" in edits:
                node.risk_level = edits["risk_level"]
            if "is_deleted" in edits:
                node.is_deleted = edits["is_deleted"]
            node.is_modified = True

        # 处理新增子节点
        if node.node_id in edit_map and "new_children" in edit_map[node.node_id]:
            for child_data in edit_map[node.node_id]["new_children"]:
                new_child = MindMapNode(
                    node_id=child_data.get("node_id", f"new_{uuid.uuid4().hex[:8]}"),
                    parent_id=node.node_id,
                    label=child_data.get("label", "新测试点"),
                    level=node.level + 1,
                    order=len(node.children) + 1,
                    node_type=child_data.get("node_type", "test_point"),
                    priority=child_data.get("priority", "P2"),
                    is_modified=True
                )
                node.children.append(new_child)

        # 递归处理子节点
        for child in node.children:
            self._update_node_recursive(child, edit_map)

    def export_to_json(self, mind_map: MindMap) -> Dict[str, Any]:
        """导出思维导图为JSON格式"""
        return {
            "map_id": mind_map.map_id,
            "analysis_id": mind_map.analysis_id,
            "title": mind_map.title,
            "version": mind_map.version,
            "iteration": mind_map.iteration,
            "total_nodes": mind_map.total_nodes,
            "root_node": self._node_to_dict(mind_map.root_node),
            "created_at": mind_map.created_at.isoformat(),
            "updated_at": mind_map.updated_at.isoformat()
        }

    def _node_to_dict(self, node: MindMapNode) -> Dict[str, Any]:
        """节点转字典"""
        return {
            "node_id": node.node_id,
            "parent_id": node.parent_id,
            "label": node.label,
            "level": node.level,
            "order": node.order,
            "node_type": node.node_type,
            "priority": node.priority,
            "test_method": node.test_method,
            "description": node.description,
            "risk_level": node.risk_level,
            "related_need_id": node.related_need_id,
            "tags": node.tags,
            "is_modified": node.is_modified,
            "is_deleted": node.is_deleted,
            "children": [self._node_to_dict(c) for c in node.children]
            if node.children else []
        }

    def import_from_json(self, data: Dict[str, Any]) -> MindMap:
        """从JSON导入思维导图"""
        root_node = self._dict_to_node(data["root_node"])

        return MindMap(
            map_id=data["map_id"],
            analysis_id=data["analysis_id"],
            title=data["title"],
            version=data["version"],
            iteration=data["iteration"],
            root_node=root_node,
            total_nodes=data["total_nodes"],
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"])
        )

    def _dict_to_node(self, data: Dict[str, Any]) -> MindMapNode:
        """字典转节点"""
        children = [
            self._dict_to_node(c) for c in data.get("children", [])
        ]
        return MindMapNode(
            node_id=data["node_id"],
            parent_id=data.get("parent_id"),
            label=data["label"],
            level=data["level"],
            order=data["order"],
            node_type=data.get("node_type", "test_point"),
            priority=data.get("priority", "P2"),
            test_method=data.get("test_method"),
            description=data.get("description"),
            risk_level=data.get("risk_level", "low"),
            related_need_id=data.get("related_need_id"),
            tags=data.get("tags", []),
            is_modified=data.get("is_modified", False),
            is_deleted=data.get("is_deleted", False),
            children=children
        )