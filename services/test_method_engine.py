"""
测试方法引擎

实现系统化的测试用例设计方法，包括：
- 等价类划分法
- 边界值分析法
- 因果图法
- 判定表法
- 场景法
- 正交实验法
- 状态迁移法

基于思维导图中的测试点，应用上述方法生成结构化测试用例。
"""
from typing import Any, Dict, List, Optional, Set, Tuple
from datetime import datetime
import json
import uuid

from core.models.deep_analysis import (
    MindMap, MindMapNode, TestMethod, TestCaseGenerationInput
)
from integrations.llm import get_llm_client
from utils.logger import get_logger

logger = get_logger(__name__)


class TestMethodEngine:
    """
    测试方法引擎

    核心能力：
    1. 等价类划分：将输入域划分为有效等价类和无效等价类
    2. 边界值分析：基于边界值设计测试用例（min-1, min, min+1, max-1, max, max+1）
    3. 因果图法：分析输入条件的因果关系，生成判定表和测试用例
    4. 判定表法：构建条件组合和动作的判定表
    5. 场景法：模拟用户操作流程设计测试场景
    6. 正交实验法：使用正交表减少测试用例数量
    7. 状态迁移法：基于状态迁移图设计测试用例
    """

    def __init__(self):
        self._llm_client = get_llm_client()

    def generate_test_cases(
        self,
        mind_map: MindMap,
        test_methods: Optional[List[TestMethod]] = None,
        iteration: int = 1,
        previous_cases: Optional[List[dict]] = None,
        feedback: str = ""
    ) -> List[Dict[str, Any]]:
        """
        基于思维导图生成测试用例

        Args:
            mind_map: 已确认的思维导图
            test_methods: 应用的测试方法列表
            iteration: 当前迭代次数
            previous_cases: 上一轮测试用例
            feedback: 用户反馈

        Returns:
            生成的测试用例列表
        """
        if test_methods is None:
            test_methods = [
                TestMethod.EQUIVALENCE_CLASS,
                TestMethod.BOUNDARY_VALUE,
                TestMethod.CAUSE_EFFECT,
            ]

        all_test_cases = []

        # 收集所有测试点节点
        test_points = self._collect_test_points(mind_map.root_node)

        logger.info(
            f"开始生成测试用例: 测试点={len(test_points)}, "
            f"方法={[m.value for m in test_methods]}, 迭代={iteration}"
        )

        for tp in test_points:
            # 确定使用的测试方法
            node_method = self._get_method_for_node(tp, test_methods)

            for method in node_method:
                try:
                    cases = self._apply_test_method(
                        tp, method, iteration, previous_cases, feedback
                    )
                    all_test_cases.extend(cases)
                except Exception as e:
                    logger.error(
                        f"生成测试用例失败: 节点={tp.node_id}, 方法={method.value}: {e}"
                    )

        # 去重
        all_test_cases = self._deduplicate_cases(all_test_cases)

        logger.info(f"测试用例生成完成: 总数={len(all_test_cases)}")
        return all_test_cases

    def _collect_test_points(
        self, node: MindMapNode
    ) -> List[MindMapNode]:
        """收集所有测试点节点"""
        points = []

        if node.node_type in ("test_point", "sub_point"):
            if not node.is_deleted:
                points.append(node)

        for child in node.children:
            points.extend(self._collect_test_points(child))

        return points

    def _get_method_for_node(
        self, node: MindMapNode, default_methods: List[TestMethod]
    ) -> List[TestMethod]:
        """根据节点属性确定测试方法"""
        if node.test_method:
            try:
                return [TestMethod(node.test_method)]
            except ValueError:
                pass

        # 根据节点描述推断
        desc = (node.description or "").lower()
        if any(kw in desc for kw in ["边界", "范围", "最大", "最小", "长度"]):
            return [TestMethod.BOUNDARY_VALUE]
        if any(kw in desc for kw in ["异常", "错误", "失败", "超时"]):
            return [TestMethod.CAUSE_EFFECT]
        if any(kw in desc for kw in ["流程", "场景", "步骤"]):
            return [TestMethod.SCENARIO]

        return default_methods

    def _apply_test_method(
        self,
        test_point: MindMapNode,
        method: TestMethod,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """应用测试方法生成测试用例"""
        method_handlers = {
            TestMethod.EQUIVALENCE_CLASS: self._generate_equivalence_class_cases,
            TestMethod.BOUNDARY_VALUE: self._generate_boundary_value_cases,
            TestMethod.CAUSE_EFFECT: self._generate_cause_effect_cases,
            TestMethod.DECISION_TABLE: self._generate_decision_table_cases,
            TestMethod.SCENARIO: self._generate_scenario_cases,
            TestMethod.ORTHOGONAL: self._generate_orthogonal_cases,
            TestMethod.STATE_TRANSITION: self._generate_state_transition_cases,
        }

        handler = method_handlers.get(method)
        if handler:
            return handler(test_point, iteration, previous_cases, feedback)
        return []

    def _generate_equivalence_class_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        等价类划分法

        将输入域划分为有效等价类和无效等价类，每个等价类至少设计一个测试用例。
        """
        prompt = f"""你是一位测试工程师。请使用**等价类划分法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 识别所有输入条件
2. 为每个输入条件划分有效等价类和无效等价类
3. 为每个等价类设计至少1个测试用例
4. 有效等价类应覆盖所有合法的输入组合
5. 无效等价类每次只覆盖一个无效输入

以JSON数组格式输出，每个用例包含：
{{"test_id": "EC-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "等价类划分",
  "equivalence_class": "有效/无效", "test_data": {{}}, "expected_result": "期望结果",
  "preconditions": "前置条件", "steps": ["步骤1", "步骤2"], "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "equivalence_class")

    def _generate_boundary_value_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        边界值分析法

        基于边界值设计测试用例：最小值-1, 最小值, 最小值+1, 最大值-1, 最大值, 最大值+1
        """
        prompt = f"""你是一位测试工程师。请使用**边界值分析法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 识别所有数值/范围/长度等输入边界
2. 对每个边界使用：边界值-1, 边界值, 边界值+1（如最小值-1, 最小值, 最小值+1, 最大值-1, 最大值, 最大值+1）
3. 考虑特殊边界：0值、空值、负值、超长值
4. 明确标注每个用例测试的边界是什么

以JSON数组格式输出，每个用例包含：
{{"test_id": "BV-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "边界值分析",
  "boundary": "测试的具体边界值说明", "test_data": {{}}, "expected_result": "期望结果",
  "preconditions": "前置条件", "steps": ["步骤1", "步骤2"], "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "boundary_value")

    def _generate_cause_effect_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        因果图法

        分析输入条件（因）和输出结果（果）之间的因果关系，生成判定表和测试用例。
        """
        prompt = f"""你是一位测试工程师。请使用**因果图法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 分析输入条件（原因）和输出结果（结果）
2. 识别因果关系（与、或、非等逻辑关系）
3. 构建简化的判定表
4. 将判定表每一列转化为一个测试用例

以JSON数组格式输出，每个用例包含：
{{"test_id": "CE-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "因果图法",
  "causes": ["原因1", "原因2"], "effects": ["结果1"], "test_data": {{}},
  "expected_result": "期望结果", "preconditions": "前置条件",
  "steps": ["步骤1", "步骤2"], "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "cause_effect")

    def _generate_decision_table_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        判定表法

        构建条件组合和动作的判定表，覆盖所有条件组合。
        """
        prompt = f"""你是一位测试工程师。请使用**判定表法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 列出所有条件（输入条件）
2. 列出所有动作（预期结果）
3. 构建判定表，列出所有条件组合
4. 简化判定表，消除冗余组合
5. 为每个有效组合设计测试用例

以JSON数组格式输出，每个用例包含：
{{"test_id": "DT-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "判定表法",
  "conditions": {{"条件1": true, "条件2": false}}, "actions": ["动作1"],
  "test_data": {{}}, "expected_result": "期望结果", "preconditions": "前置条件",
  "steps": ["步骤1", "步骤2"], "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "decision_table")

    def _generate_scenario_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        场景法

        模拟用户操作流程设计端到端测试场景。
        """
        prompt = f"""你是一位测试工程师。请使用**场景法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 设计基本流（Happy Path）：正常业务流程
2. 设计备选流：合法但非主流程的分支路径
3. 设计异常流：异常情况处理流程
4. 每个场景包含完整的操作步骤

以JSON数组格式输出，每个用例包含：
{{"test_id": "SC-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "场景法",
  "scenario_type": "基本流/备选流/异常流", "test_data": {{}}, "expected_result": "期望结果",
  "preconditions": "前置条件", "steps": ["步骤1", "步骤2", "步骤3"],
  "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "scenario")

    def _generate_orthogonal_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        正交实验法

        使用正交表从多因素多水平的组合中选取代表性测试用例。
        """
        prompt = f"""你是一位测试工程师。请使用**正交实验法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 识别影响测试结果的因素和水平
2. 选择合适的正交表
3. 根据正交表设计测试用例，确保因素水平的均匀分布
4. 补充正交表未覆盖但重要的边界组合

以JSON数组格式输出，每个用例包含：
{{"test_id": "OG-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "正交实验法",
  "factors": {{"因素1": "水平1", "因素2": "水平2"}}, "test_data": {{}},
  "expected_result": "期望结果", "preconditions": "前置条件",
  "steps": ["步骤1", "步骤2"], "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "orthogonal")

    def _generate_state_transition_cases(
        self,
        test_point: MindMapNode,
        iteration: int,
        previous_cases: Optional[List[dict]],
        feedback: str
    ) -> List[Dict[str, Any]]:
        """
        状态迁移法

        基于状态迁移图设计测试用例，覆盖所有状态和迁移路径。
        """
        prompt = f"""你是一位测试工程师。请使用**状态迁移法**为以下测试点设计测试用例。

测试点: {test_point.label}
描述: {test_point.description or '无'}
优先级: {test_point.priority}

请按以下规则设计：
1. 识别所有可能的状态
2. 定义状态之间的迁移条件和触发事件
3. 设计测试用例覆盖所有状态迁移
4. 确保覆盖非法状态迁移（异常路径）

以JSON数组格式输出，每个用例包含：
{{"test_id": "ST-{test_point.node_id}-001", "title": "测试用例标题", "test_method": "状态迁移法",
  "from_state": "初始状态", "to_state": "目标状态", "trigger": "触发事件",
  "test_data": {{}}, "expected_result": "期望结果", "preconditions": "前置条件",
  "steps": ["步骤1", "步骤2"], "priority": "{test_point.priority}"}}

只输出JSON数组。"""

        return self._parse_cases_from_llm(prompt, test_point, "state_transition")

    def _parse_cases_from_llm(
        self, prompt: str, test_point: MindMapNode, method_name: str
    ) -> List[Dict[str, Any]]:
        """从LLM响应解析测试用例"""
        try:
            result = self._llm_client.generate(prompt)
            cases = json.loads(result)

            # 补充公共字段
            for case in cases:
                case.setdefault("test_id", f"{method_name[:2].upper()}-{uuid.uuid4().hex[:8]}")
                case.setdefault("test_method", method_name)
                case.setdefault("priority", test_point.priority)
                case.setdefault("module", test_point.tags[0] if test_point.tags else "")
                case.setdefault("related_test_point", test_point.node_id)
                case.setdefault("source_node", test_point.label)

            return cases
        except json.JSONDecodeError as e:
            logger.warning(f"LLM返回JSON解析失败 ({method_name}): {e}")
            return []
        except Exception as e:
            logger.opt(exception=True).error(f"生成测试用例失败 ({method_name}): {e}")
            return []

    def _deduplicate_cases(self, cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """去重测试用例"""
        seen_titles = set()
        unique_cases = []

        for case in cases:
            title = case.get("title", "")
            steps = str(case.get("steps", ""))
            key = f"{title}|{steps}"

            if key not in seen_titles:
                seen_titles.add(key)
                # 生成唯一ID
                case["test_id"] = f"TC-{uuid.uuid4().hex[:8].upper()}"
                unique_cases.append(case)

        return unique_cases

    def get_method_description(self, method: TestMethod) -> Dict[str, str]:
        """获取测试方法描述"""
        descriptions = {
            TestMethod.EQUIVALENCE_CLASS: {
                "name": "等价类划分法",
                "description": "将输入域划分为若干等价类，从每个等价类中选取代表性数据进行测试",
                "applicable": "适用于输入域可以明确划分的场景",
                "example": "年龄输入框：有效等价类(1-120)，无效等价类(<1, >120, 非数字)"
            },
            TestMethod.BOUNDARY_VALUE: {
                "name": "边界值分析法",
                "description": "对输入或输出的边界值进行测试，是等价类划分法的补充",
                "applicable": "适用于存在明确数值范围、长度限制的输入",
                "example": "密码长度6-20位：测试5, 6, 7, 19, 20, 21位"
            },
            TestMethod.CAUSE_EFFECT: {
                "name": "因果图法",
                "description": "通过分析输入条件（因）和输出结果（果）之间的逻辑关系来设计测试用例",
                "applicable": "适用于输入条件之间存在逻辑组合关系的场景",
                "example": "登录功能：用户名+密码+验证码 → 登录成功/失败"
            },
            TestMethod.DECISION_TABLE: {
                "name": "判定表法",
                "description": "使用表格形式列出所有条件组合和对应的动作",
                "applicable": "适用于多条件组合判断的场景",
                "example": "订单状态判定：已支付+已发货+已签收 → 订单完成"
            },
            TestMethod.SCENARIO: {
                "name": "场景法",
                "description": "模拟用户使用场景，设计端到端的业务流程测试",
                "applicable": "适用于业务流程清晰的场景",
                "example": "购物流程：浏览→加购→下单→支付→确认"
            },
            TestMethod.ORTHOGONAL: {
                "name": "正交实验法",
                "description": "使用正交表从多因素多水平中选取代表性测试用例",
                "applicable": "适用于多因素多水平且因素之间相互独立的场景",
                "example": "浏览器兼容性测试：3种浏览器×3种操作系统×2种分辨率"
            },
            TestMethod.STATE_TRANSITION: {
                "name": "状态迁移法",
                "description": "基于状态迁移图设计测试用例，覆盖所有状态和迁移路径",
                "applicable": "适用于状态变化明显的场景，如工作流、订单状态",
                "example": "订单状态：待支付→已支付→已发货→已签收→已完成"
            },
        }
        return descriptions.get(method, {})