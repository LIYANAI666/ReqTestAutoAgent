"""
Prompt模板管理
内置默认模板 + config/prompts.yaml 覆盖（带版本信息）
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from langchain_core.prompts import PromptTemplate

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class PromptManager:
    """
    Prompt模板管理器

    统一管理和加载项目中的所有Prompt模板。
    加载顺序：内置默认模板 → YAML 文件覆盖（同名模板以文件为准）。
    文件缺失或格式错误时自动回退内置模板，保证生成链路可用。
    """

    def __init__(self, prompts_file: Optional[str] = None, enabled: Optional[bool] = None):
        self._templates: Dict[str, PromptTemplate] = {}
        self._versions: Dict[str, int] = {}
        self._sources: Dict[str, str] = {}
        self._enabled = settings.PROMPTS_ENABLED if enabled is None else enabled

        file_path = Path(prompts_file or settings.PROMPTS_FILE)
        if not file_path.is_absolute():
            file_path = PROJECT_ROOT / file_path
        self._prompts_file = file_path

        self._load_default_templates()
        self._load_from_file()
    
    def _load_default_templates(self) -> None:
        """加载默认的Prompt模板"""
        
        # ========== 需求解析相关 ==========
        
        self.register(
            "requirement_analysis",
            PromptTemplate(
                input_variables=["requirement_text"],
                template="""你是一个专业的需求分析师。请分析以下需求文档，提取关键信息。

需求文档：
{requirement_text}

请按以下JSON格式输出分析结果：
{{
    "function_points": [
        {{
            "name": "功能点名称",
            "description": "功能点描述",
            "input_fields": ["字段1", "字段2"],
            "output_fields": ["输出1"],
            "business_rules": ["规则1", "规则2"]
        }}
    ],
    "business_rules": ["业务规则1", "业务规则2"],
    "exception_scenarios": ["异常场景1", "异常场景2"],
    "input_fields": [
        {{
            "name": "字段名",
            "type": "string/integer/float/boolean",
            "constraints": "约束条件",
            "required": true/false
        }}
    ],
    "output_fields": ["输出字段1", "输出字段2"]
}}

只输出JSON，不要添加任何解释。"""
            )
        )
        
        self.register(
            "requirement_summary",
            PromptTemplate(
                input_variables=["requirement_text"],
                template="""你是一个专业的需求分析师。请简洁地总结以下需求的核心功能。

需求文档：
{requirement_text}

请输出：
1. 核心功能（不超过3点）
2. 关键输入字段
3. 预期输出结果

简洁回答，每点不超过一句话。"""
            )
        )
        
        # ========== 测试用例生成相关 ==========
        
        self.register(
            "testcase_generation",
            PromptTemplate(
                input_variables=["function_description", "input_fields", "test_methods"],
                template="""你是一个专业的测试工程师。请基于以下信息生成测试用例。

功能描述：
{function_description}

输入字段：
{input_fields}

测试方法：
{test_methods}

请按以下JSON格式输出测试用例：
{{
    "test_cases": [
        {{
            "test_id": "TC001",
            "title": "用例标题",
            "test_method": "使用的测试方法",
            "preconditions": ["前置条件1", "前置条件2"],
            "steps": [
                {{
                    "step_number": 1,
                    "action": "操作描述",
                    "expected_result": "预期结果"
                }}
            ],
            "test_data": {{"字段名": "测试值"}},
            "expected_result": "整体预期结果",
            "priority": "P0/P1/P2",
            "tags": ["标签1", "标签2"]
        }}
    ]
}}

只输出JSON。"""
            )
        )
        
        self.register(
            "equivalence_class_generation",
            PromptTemplate(
                input_variables=["field_name", "field_type", "constraints"],
                template="""你是一个专业的测试工程师。请对以下输入字段进行等价类划分。

字段名：{field_name}
字段类型：{field_type}
约束条件：{constraints}

请按以下JSON格式输出等价类划分结果：
{{
    "valid_equivalence_classes": [
        {{
            "class_id": "EC01",
            "description": "有效等价类描述",
            "representative_values": ["代表值1", "代表值2"],
            "reason": "为什么这些值属于同一等价类"
        }}
    ],
    "invalid_equivalence_classes": [
        {{
            "class_id": "EC11",
            "description": "无效等价类描述",
            "representative_values": ["代表值1"],
            "reason": "为什么这些值会导致错误"
        }}
    ]
}}

只输出JSON。"""
            )
        )
        
        self.register(
            "boundary_value_generation",
            PromptTemplate(
                input_variables=["field_name", "value_range"],
                template="""你是一个专业的测试工程师。请对以下输入字段进行边界值分析。

字段名：{field_name}
取值范围：{value_range}

请按以下JSON格式输出边界值分析结果：
{{
    "boundary_points": [
        {{
            "value": "边界值",
            "type": "最小值-1/最小值/最小值+1/正常值/最大值-1/最大值/最大值+1",
            "expected_result": "预期结果",
            "test_case_title": "测试用例标题"
        }}
    ]
}}

只输出JSON。"""
            )
        )
        
        self.register(
            "scenario_test_generation",
            PromptTemplate(
                input_variables=["business_flow", "alternative_flows"],
                template="""你是一个专业的测试工程师。请基于业务流程生成场景测试用例。

基本流程：
{business_flow}

备选流程（异常场景）：
{alternative_flows}

请按以下JSON格式输出场景测试用例：
{{
    "scenarios": [
        {{
            "scenario_id": "SC01",
            "title": "场景标题",
            "description": "场景描述",
            "flow": ["步骤1", "步骤2", "步骤3"],
            "test_data": {{"key": "value"}},
            "expected_result": "预期结果",
            "priority": "P0/P1/P2"
        }}
    ]
}}

只输出JSON。"""
            )
        )
        
        # ========== BUG相关 ==========
        
        self.register(
            "bug_analysis",
            PromptTemplate(
                input_variables=["bug_title", "bug_description", "reproduction_steps"],
                template="""你是一个专业的测试分析师。请分析以下BUG，提取关键信息。

BUG标题：{bug_title}
BUG描述：{bug_description}
复现步骤：
{reproduction_steps}

请按以下JSON格式输出分析结果：
{{
    "bug_type": "BUG类型（功能缺陷/性能问题/界面问题/安全问题等）",
    "root_cause": "根本原因分析",
    "impact_scope": "影响范围",
    "related_functions": ["相关功能1", "相关功能2"],
    "prevention_measures": ["预防措施1", "预防措施2"],
    "related_test_scenarios": ["相关测试场景1", "相关测试场景2"]
}}

只输出JSON。"""
            )
        )
        
        self.register(
            "bug_similarity_search",
            PromptTemplate(
                input_variables=["query_bug", "historical_bugs"],
                template="""你是一个专业的测试分析师。请找出与以下BUG最相似的历史BUG。

当前BUG：
{query_bug}

历史BUG列表：
{historical_bugs}

请按以下JSON格式输出相似BUG：
{{
    "similar_bugs": [
        {{
            "bug_id": "BUG001",
            "similarity_score": 0.85,
            "similarity_reasons": ["相似原因1", "相似原因2"],
            "lessons_learned": "从这个BUG学到的经验"
        }}
    ]
}}

只输出JSON。"""
            )
        )
        
        # ========== 变更检测相关 ==========
        
        self.register(
            "change_detection",
            PromptTemplate(
                input_variables=["original_requirement", "new_requirement"],
                template="""你是一个专业的需求分析师。请比较两个需求文档的差异。

原需求：
{original_requirement}

新需求：
{new_requirement}

请按以下JSON格式输出变更分析：
{{
    "changes": [
        {{
            "change_type": "新增/修改/删除",
            "element": "变更的元素",
            "old_value": "旧值（如适用）",
            "new_value": "新值（如适用）",
            "impact": "影响分析"
        }}
    ],
    "affected_test_cases": ["需要更新的用例ID或类型"],
    "risk_level": "高/中/低"
}}

只输出JSON。"""
            )
        )
        
        # ========== 用例评审相关 ==========
        
        self.register(
            "testcase_review",
            PromptTemplate(
                input_variables=["testcase_content"],
                template="""你是一个资深测试专家。请评审以下测试用例，指出问题并提供改进建议。

测试用例：
{testcase_content}

请输出：
1. 优点（1-2点）
2. 问题（2-3点）
3. 改进建议（2-3条）

简洁专业地回答。"""
            )
        )
        
        logger.info(f"Prompt模板加载完成，共 {len(self._templates)} 个模板")
    
    def register(
        self,
        name: str,
        template: PromptTemplate,
        version: int = 1,
        source: str = "builtin",
    ) -> None:
        """
        注册Prompt模板
        
        Args:
            name: 模板名称
            template: PromptTemplate实例
            version: 模板版本号
            source: 来源（builtin / yaml）
        """
        self._templates[name] = template
        self._versions[name] = version
        self._sources[name] = source
        logger.debug(f"注册Prompt模板: {name}（v{version}, {source}）")

    @staticmethod
    def _parse_spec(spec: Any) -> tuple[str, int]:
        """解析 YAML 中的单个模板配置"""
        if isinstance(spec, str):
            text, version = spec, 1
        elif isinstance(spec, dict):
            text = spec.get("template")
            version = int(spec.get("version", 1))
        else:
            raise ValueError("配置项必须是字符串或包含 template 的映射")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("template 不能为空")
        if version < 1:
            raise ValueError("version 必须为正整数")
        return text, version

    def _load_from_file(self) -> None:
        """使用 YAML 文件覆盖内置模板；异常时静默回退"""
        if not self._enabled:
            logger.info("Prompt 覆盖已关闭（PROMPTS_ENABLED=false），使用内置模板")
            return
        if not self._prompts_file.exists():
            logger.warning(f"未找到 Prompt 配置文件 {self._prompts_file}，使用内置模板")
            return
        try:
            raw = yaml.safe_load(self._prompts_file.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            logger.error(f"Prompt 配置文件解析失败，使用内置模板: {exc}")
            return
        if not isinstance(raw, dict):
            logger.error("Prompt 配置文件根节点必须是映射，使用内置模板")
            return

        loaded = 0
        for name, spec in raw.items():
            try:
                template_text, version = self._parse_spec(spec)
                self.register(
                    str(name),
                    PromptTemplate.from_template(template_text),
                    version=version,
                    source="yaml",
                )
                loaded += 1
            except Exception as exc:
                logger.warning(f"跳过无效 Prompt 配置 {name}: {exc}")
        logger.info(
            f"Prompt 文件加载完成：{loaded}/{len(raw)} 个模板来自 {self._prompts_file}"
        )

    def reload(self) -> int:
        """重新加载内置模板与外部文件，返回模板总数"""
        self._templates.clear()
        self._versions.clear()
        self._sources.clear()
        self._load_default_templates()
        self._load_from_file()
        return len(self._templates)

    def get_version(self, name: str) -> int:
        """获取模板版本号，不存在返回 0"""
        return self._versions.get(name, 0)

    def get_source(self, name: str) -> str:
        """获取模板来源（builtin / yaml）"""
        return self._sources.get(name, "unknown")
    
    def get(self, name: str) -> Optional[PromptTemplate]:
        """
        获取Prompt模板
        
        Args:
            name: 模板名称
        
        Returns:
            PromptTemplate实例
        """
        return self._templates.get(name)
    
    def get_template(self, name: str, **kwargs) -> Optional[str]:
        """
        获取格式化后的Prompt
        
        Args:
            name: 模板名称
            **kwargs: 格式化参数
        
        Returns:
            格式化后的Prompt字符串
        """
        template = self.get(name)
        if template:
            return template.format(**kwargs)
        return None
    
    def list_templates(self) -> List[str]:
        """
        列出所有模板名称
        
        Returns:
            模板名称列表
        """
        return list(self._templates.keys())
    
    def exists(self, name: str) -> bool:
        """
        检查模板是否存在
        
        Args:
            name: 模板名称
        
        Returns:
            是否存在
        """
        return name in self._templates


# 全局Prompt管理器实例
_prompt_manager: Optional[PromptManager] = None


def get_prompt_manager() -> PromptManager:
    """
    获取全局Prompt管理器实例
    
    Returns:
        PromptManager实例
    """
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager