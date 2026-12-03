"""
深度需求分析Agent

对需求文档进行深度分析，识别显性需求、隐性需求、边界条件、异常场景和非功能性需求。
这是三次迭代工作流的核心引擎。
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
import json
import hashlib

from agents.base.base_agent import BaseAgent, AgentResult
from integrations.llm import get_llm_client, get_prompt_manager
from core.models.deep_analysis import (
    DeepAnalysisResult, AnalyzedNeed, NeedType, QualityScore
)
from utils.logger import get_logger

logger = get_logger(__name__)


class DeepAnalyzerAgent(BaseAgent):
    """
    深度需求分析Agent

    对需求文档进行多维度深度分析：
    1. 显性需求提取 - 文档中明确描述的功能需求
    2. 隐性需求推断 - 基于上下文和行业最佳实践推断的隐含需求
    3. 边界条件分析 - 输入/输出的边界值和临界条件
    4. 异常场景识别 - 错误处理、异常流程、降级策略
    5. 非功能性需求挖掘 - 性能、安全、可用性、兼容性等

    支持三次迭代优化，每次迭代基于用户反馈进行针对性改进。
    """

    def __init__(self):
        super().__init__(
            name="deep_analyzer",
            description="深度需求分析，识别显性+隐性需求，支持迭代优化",
            max_retries=3,
            timeout=300
        )

        self._prompt_manager = get_prompt_manager()

    @property
    def _llm_client(self):
        """按调用时解析客户端：Service 为模块级单例，若在 __init__ 里捕获，会把首个请求用户的模型配置泄漏给后续所有用户"""
        return get_llm_client(task="analysis")

    def validate_input(self, input_data: Any) -> bool:
        if isinstance(input_data, dict):
            if "text" in input_data and input_data["text"]:
                return True
            if "file_path" in input_data and input_data["file_path"]:
                return True
        if isinstance(input_data, str) and input_data.strip():
            return True
        logger.error("深度分析输入数据无效：需要提供text或file_path字段")
        return False

    def pre_process(self, input_data: Any, **kwargs) -> Dict[str, Any]:
        result = {}
        if isinstance(input_data, str):
            result["text"] = input_data.strip()
            result["source"] = "direct_input"
        elif isinstance(input_data, dict):
            if "text" in input_data:
                result["text"] = input_data["text"].strip()
                result["source"] = "direct_input"
            elif "file_path" in input_data:
                result["text"] = self._load_file_content(input_data["file_path"])
                result["source"] = "file"
                result["file_path"] = input_data["file_path"]
            else:
                result["text"] = str(input_data)
                result["source"] = "unknown"

        result["iteration"] = kwargs.get("iteration", 1)
        result["previous_feedback"] = kwargs.get("previous_feedback", "")
        result["previous_analysis"] = kwargs.get("previous_analysis", None)

        if self._context:
            self._context.metadata["source"] = result.get("source", "unknown")
            self._context.metadata["iteration"] = result["iteration"]

        return result

    def _load_file_content(self, file_path: str) -> str:
        try:
            from utils.document_parser.pdf_parser import PDFParser
            parser = PDFParser()
            parse_result = parser.parse(file_path)
            if parse_result.get("success"):
                return parse_result.get("content", "")
            else:
                raise ValueError(f"文件解析失败: {parse_result.get('error')}")
        except Exception as e:
            logger.opt(exception=True).error(f"加载文件失败: {str(e)}")
            raise

    def execute(self, input_data: Dict[str, Any], **kwargs) -> AgentResult:
        requirement_text = input_data.get("text", "")
        if not requirement_text:
            return AgentResult.failure("需求文本为空")

        iteration = input_data.get("iteration", 1)
        previous_feedback = input_data.get("previous_feedback", "")
        previous_analysis = input_data.get("previous_analysis")

        analysis_id = hashlib.md5(
            (requirement_text[:200] + str(datetime.now().timestamp())).encode()
        ).hexdigest()[:16]

        self._context.add_step("deep_analysis_start", {
            "text_length": len(requirement_text),
            "iteration": iteration,
            "has_feedback": bool(previous_feedback)
        })

        try:
            # 检测LLM是否可用，不可用时使用关键词规则降级
            llm_available = self._check_llm_available()

            # Step 1: 文档摘要与系统边界识别
            if llm_available:
                summary = self._generate_document_summary(requirement_text)
            else:
                summary = self._generate_summary_fallback(requirement_text)
            self._context.add_step("summary_complete", {"summary_length": len(summary)})

            # Step 2: 显性需求提取
            if llm_available:
                explicit_needs = self._extract_explicit_needs(requirement_text, previous_feedback)
            else:
                explicit_needs = self._extract_explicit_needs_fallback(requirement_text)
            self._context.add_step("explicit_extracted", {"count": len(explicit_needs)})

            # Step 3: 隐性需求推断
            if llm_available:
                implicit_needs = self._infer_implicit_needs(
                    requirement_text, explicit_needs, previous_feedback
                )
            else:
                implicit_needs = self._infer_implicit_needs_fallback(requirement_text, explicit_needs)
            self._context.add_step("implicit_inferred", {"count": len(implicit_needs)})

            # Step 4: 边界条件分析
            if llm_available:
                boundary_conditions = self._analyze_boundaries(
                    requirement_text, explicit_needs, previous_feedback
                )
            else:
                boundary_conditions = self._analyze_boundaries_fallback(requirement_text, explicit_needs)
            self._context.add_step("boundaries_analyzed", {"count": len(boundary_conditions)})

            # Step 5: 异常场景识别
            if llm_available:
                exception_scenarios = self._identify_exceptions(
                    requirement_text, explicit_needs, previous_feedback
                )
            else:
                exception_scenarios = self._identify_exceptions_fallback(requirement_text)
            self._context.add_step("exceptions_identified", {"count": len(exception_scenarios)})

            # Step 6: 非功能性需求挖掘
            if llm_available:
                non_functional_needs = self._extract_non_functional(
                    requirement_text, previous_feedback
                )
            else:
                non_functional_needs = self._extract_non_functional_fallback(requirement_text)
            self._context.add_step("non_functional_extracted", {"count": len(non_functional_needs)})

            # Step 7: 全局分析
            global_analysis = self._perform_global_analysis_fallback(requirement_text, explicit_needs)
            self._context.add_step("global_analysis_complete", {})

            # Step 8: 质量评分
            quality_score = self._calculate_quality_score(
                explicit_needs, implicit_needs, boundary_conditions,
                exception_scenarios, non_functional_needs, iteration
            )

            # 构建结果
            result = DeepAnalysisResult(
                analysis_id=analysis_id,
                source_document=input_data.get("file_path", "直接输入"),
                document_summary=summary,
                explicit_needs=explicit_needs,
                implicit_needs=implicit_needs,
                boundary_conditions=boundary_conditions,
                exception_scenarios=exception_scenarios,
                non_functional_needs=non_functional_needs,
                system_boundaries=global_analysis.get("system_boundaries", []),
                key_entities=global_analysis.get("key_entities", []),
                data_flows=global_analysis.get("data_flows", []),
                integration_points=global_analysis.get("integration_points", []),
                constraints=global_analysis.get("constraints", []),
                assumptions=global_analysis.get("assumptions", []),
                quality_score=quality_score,
                created_at=datetime.now()
            )

            self._context.add_step("analysis_complete", {
                "total_needs": (
                    len(explicit_needs) + len(implicit_needs) +
                    len(boundary_conditions) + len(exception_scenarios) +
                    len(non_functional_needs)
                )
            })

            return AgentResult.success(
                data={
                    "analysis": result,
                    "iteration": iteration
                },
                metrics={
                    "explicit_count": len(explicit_needs),
                    "implicit_count": len(implicit_needs),
                    "boundary_count": len(boundary_conditions),
                    "exception_count": len(exception_scenarios),
                    "non_functional_count": len(non_functional_needs),
                    "quality_score": quality_score.overall,
                    "iteration": iteration
                }
            )

        except Exception as e:
            logger.opt(exception=True).error(f"深度分析失败: {str(e)}")
            return AgentResult.failure(f"深度分析失败: {str(e)}")

    def _generate_document_summary(self, text: str) -> str:
        prompt = f"""你是一位资深系统分析师。请用200字以内总结以下需求文档的核心内容和目标。

需求文档：
{text}

请从以下维度概括：
1. 系统/功能的核心目标
2. 主要用户角色
3. 核心业务流程
4. 关键输入输出"""
        return self._llm_client.generate(prompt)

    def _extract_explicit_needs(
        self, text: str, previous_feedback: str = ""
    ) -> List[AnalyzedNeed]:
        feedback_context = ""
        if previous_feedback:
            feedback_context = f"\n\n上轮迭代用户反馈（请重点关注并改进）：\n{previous_feedback}"

        prompt = f"""你是一位资深测试分析师。请从以下需求文档中提取所有**显性需求**（文档中明确描述的功能需求）。

需求文档：
{text}{feedback_context}

请以JSON格式输出，每个需求包含以下字段：
- need_id: 需求编号（如EXP-001）
- description: 需求描述（一句话清晰描述）
- priority: 优先级（P0/P1/P2/P3）
- related_modules: 关联模块列表
- risks: 潜在风险点
- acceptance_criteria: 验收标准
- dependencies: 依赖项
- test_points: 初步测试点（3-5个）

只输出JSON数组，不要添加任何解释。格式示例：
[{{"need_id": "EXP-001", "description": "...", "priority": "P0", "related_modules": ["模块A"], "risks": ["风险1"], "acceptance_criteria": ["验收标准1"], "dependencies": ["依赖1"], "test_points": ["测试点1", "测试点2"]}}]"""

        return self._parse_needs_from_llm(prompt, NeedType.EXPLICIT)

    def _infer_implicit_needs(
        self, text: str, explicit_needs: List[AnalyzedNeed], previous_feedback: str = ""
    ) -> List[AnalyzedNeed]:
        explicit_summary = "\n".join([
            f"- {n.need_id}: {n.description}" for n in explicit_needs
        ])

        feedback_context = ""
        if previous_feedback:
            feedback_context = f"\n\n上轮迭代用户反馈（请重点关注并改进）：\n{previous_feedback}"

        prompt = f"""你是一位资深测试分析师。基于以下需求文档和已识别的显性需求，推断**隐性需求**（文档未明确说明但隐含的需求，包括用户体验、数据一致性、并发安全、容错处理、日志记录等）。

需求文档：
{text}

已识别的显性需求：
{explicit_summary}{feedback_context}

请以JSON格式输出推断的隐性需求。每个需求包含：
- need_id: 需求编号（如IMP-001）
- description: 需求描述
- priority: 优先级（P0/P1/P2/P3）
- related_modules: 关联模块
- risks: 潜在风险
- acceptance_criteria: 验收标准
- dependencies: 依赖项
- test_points: 初步测试点

请从以下维度思考隐性需求：
1. 数据一致性（重复提交、并发修改、数据回滚）
2. 用户体验（加载状态、空状态、错误提示、操作反馈）
3. 安全性（权限校验、数据脱敏、操作审计）
4. 可维护性（日志记录、监控告警、配置管理）
5. 兼容性（浏览器兼容、移动端适配、API版本兼容）

只输出JSON数组。"""

        return self._parse_needs_from_llm(prompt, NeedType.IMPLICIT)

    def _analyze_boundaries(
        self, text: str, explicit_needs: List[AnalyzedNeed], previous_feedback: str = ""
    ) -> List[AnalyzedNeed]:
        explicit_summary = "\n".join([
            f"- {n.need_id}: {n.description}" for n in explicit_needs[:10]
        ])

        feedback_context = ""
        if previous_feedback:
            feedback_context = f"\n\n上轮迭代用户反馈（请重点关注并改进）：\n{previous_feedback}"

        prompt = f"""你是一位资深测试分析师。针对以下需求文档，分析所有**边界条件**（输入边界、输出边界、数值范围、时间范围、容量限制等）。

需求文档：
{text}

关键需求：
{explicit_summary}{feedback_context}

请以JSON格式输出边界条件。每个边界条件包含：
- need_id: 编号（如BND-001）
- description: 边界条件描述（明确说明最小值/最大值/临界值/边界值）
- priority: 优先级
- related_modules: 关联模块
- risks: 边界溢出风险
- acceptance_criteria: 验收标准
- test_points: 边界测试点（如：最小值-1, 最小值, 最小值+1, 最大值-1, 最大值, 最大值+1）

重点关注：
1. 数值输入的最小值/最大值/零值/负值
2. 字符串长度限制（空字符串/最小长度/最大长度/超长）
3. 列表/集合的边界（空列表/单元素/最大容量/超容量）
4. 时间范围的边界（过去时间/当前时间/未来时间/跨天/跨月）
5. 文件大小的边界（0字节/最小/最大/超限）

只输出JSON数组。"""

        return self._parse_needs_from_llm(prompt, NeedType.BOUNDARY)

    def _identify_exceptions(
        self, text: str, explicit_needs: List[AnalyzedNeed], previous_feedback: str = ""
    ) -> List[AnalyzedNeed]:
        explicit_summary = "\n".join([
            f"- {n.need_id}: {n.description}" for n in explicit_needs[:10]
        ])

        feedback_context = ""
        if previous_feedback:
            feedback_context = f"\n\n上轮迭代用户反馈（请重点关注并改进）：\n{previous_feedback}"

        prompt = f"""你是一位资深测试分析师。针对以下需求文档，识别所有**异常场景**（网络异常、服务不可用、数据异常、权限不足、并发冲突等）。

需求文档：
{text}

关键需求：
{explicit_summary}{feedback_context}

请以JSON格式输出异常场景。每个异常场景包含：
- need_id: 编号（如EXC-001）
- description: 异常场景描述
- priority: 优先级
- related_modules: 关联模块
- risks: 异常影响
- acceptance_criteria: 验收标准（期望的异常处理行为）
- test_points: 异常测试点

请从以下维度思考：
1. 网络异常（超时、断网、慢网络）
2. 服务异常（后端500、数据库不可用、第三方服务超时）
3. 数据异常（格式错误、必填字段缺失、类型不匹配、SQL注入、XSS）
4. 权限异常（未登录、权限不足、Token过期）
5. 并发异常（重复提交、乐观锁冲突、死锁）
6. 资源异常（磁盘满、内存不足、文件句柄耗尽）

只输出JSON数组。"""

        return self._parse_needs_from_llm(prompt, NeedType.EXCEPTION)

    def _extract_non_functional(
        self, text: str, previous_feedback: str = ""
    ) -> List[AnalyzedNeed]:
        feedback_context = ""
        if previous_feedback:
            feedback_context = f"\n\n上轮迭代用户反馈（请重点关注并改进）：\n{previous_feedback}"

        prompt = f"""你是一位资深测试分析师。针对以下需求文档，挖掘**非功能性需求**（性能、安全、可用性、兼容性、可扩展性等）。

需求文档：
{text}{feedback_context}

请以JSON格式输出非功能性需求。每个需求包含：
- need_id: 编号（如NFR-001）
- description: 需求描述（含具体指标，如"响应时间<200ms"）
- priority: 优先级
- related_modules: 关联模块
- risks: 不满足的风险
- acceptance_criteria: 验收标准（量化指标）
- test_points: 测试点

请从以下维度思考：
1. 性能（响应时间、吞吐量、并发用户数、资源占用）
2. 安全性（认证鉴权、数据加密、防注入、防CSRF）
3. 可用性（SLA 99.9%、故障恢复时间、降级策略）
4. 兼容性（浏览器、操作系统、分辨率、API版本）
5. 可扩展性（水平扩展、数据分区、负载均衡）
6. 可靠性（数据备份、容灾、数据一致性）

只输出JSON数组。"""

        return self._parse_needs_from_llm(prompt, NeedType.NON_FUNCTIONAL)

    def _perform_global_analysis(
        self, text: str, explicit_needs: List[AnalyzedNeed]
    ) -> Dict[str, List[str]]:
        needs_summary = "\n".join([
            f"- {n.need_id}: {n.description}" for n in explicit_needs[:10]
        ])

        prompt = f"""你是一位资深系统架构师。请对以下需求文档进行全局架构分析。

需求文档：
{text}

核心需求：
{needs_summary}

请以JSON格式输出以下分析结果：
{{
    "system_boundaries": ["系统边界描述1", "系统边界描述2"],
    "key_entities": ["核心实体1（如用户、订单）", "核心实体2"],
    "data_flows": ["数据流向1（如：用户→前端→API→数据库）", "数据流向2"],
    "integration_points": ["集成点1（如：支付网关API）", "集成点2"],
    "constraints": ["约束条件1（如：必须兼容IE11）", "约束条件2"],
    "assumptions": ["假设条件1（如：假设用户已注册）", "假设条件2"]
}}

只输出JSON，不要添加任何解释。"""

        try:
            result = self._llm_client.generate(prompt)
            return json.loads(result)
        except Exception as e:
            logger.warning(f"全局分析JSON解析失败: {e}")
            return {
                "system_boundaries": [],
                "key_entities": [],
                "data_flows": [],
                "integration_points": [],
                "constraints": [],
                "assumptions": []
            }

    def _calculate_quality_score(
        self,
        explicit_needs: List[AnalyzedNeed],
        implicit_needs: List[AnalyzedNeed],
        boundary_conditions: List[AnalyzedNeed],
        exception_scenarios: List[AnalyzedNeed],
        non_functional_needs: List[AnalyzedNeed],
        iteration: int
    ) -> QualityScore:
        total = (
            len(explicit_needs) + len(implicit_needs) +
            len(boundary_conditions) + len(exception_scenarios) +
            len(non_functional_needs)
        )

        completeness = min(1.0, total / 20.0)

        if implicit_needs:
            accuracy = 0.7 + min(0.3, len(implicit_needs) * 0.05)
        else:
            accuracy = 0.5

        coverage = min(1.0, (
            (1.0 if explicit_needs else 0) * 0.3 +
            (1.0 if implicit_needs else 0) * 0.2 +
            (1.0 if boundary_conditions else 0) * 0.2 +
            (1.0 if exception_scenarios else 0) * 0.15 +
            (1.0 if non_functional_needs else 0) * 0.15
        ))

        iteration_bonus = min(0.15, (iteration - 1) * 0.05)
        overall = min(1.0, (completeness * 0.4 + accuracy * 0.3 + coverage * 0.3) + iteration_bonus)

        return QualityScore(
            completeness=round(completeness, 2),
            accuracy=round(accuracy, 2),
            coverage=round(coverage, 2),
            overall=round(overall, 2),
            details={
                "total_needs": total,
                "iteration": iteration,
                "iteration_bonus": iteration_bonus
            }
        )

    def _parse_needs_from_llm(self, prompt: str, need_type: NeedType) -> List[AnalyzedNeed]:
        try:
            result = self._llm_client.generate(prompt)
            needs_data = json.loads(result)
            if isinstance(needs_data, dict) and "needs" in needs_data:
                needs_data = needs_data["needs"]

            analyzed_needs = []
            for item in needs_data:
                analyzed_needs.append(AnalyzedNeed(
                    need_id=item.get("need_id", f"{need_type.value[:3].upper()}-{len(analyzed_needs)+1:03d}"),
                    description=item.get("description", ""),
                    need_type=need_type,
                    priority=item.get("priority", "P2"),
                    related_modules=item.get("related_modules", []),
                    risks=item.get("risks", []),
                    acceptance_criteria=item.get("acceptance_criteria", []),
                    dependencies=item.get("dependencies", []),
                    test_points=item.get("test_points", [])
                ))
            return analyzed_needs
        except json.JSONDecodeError as e:
            logger.warning(f"LLM返回JSON解析失败 ({need_type.value}): {e}")
            return []
        except Exception as e:
            logger.opt(exception=True).error(f"解析需求失败 ({need_type.value}): {e}")
            return []

    # ==================== LLM降级方法（关键词规则引擎） ====================

    def _check_llm_available(self) -> bool:
        """检测LLM是否可用"""
        try:
            test_result = self._llm_client.generate("test")
            return test_result is not None and len(test_result) > 0
        except Exception:
            logger.warning("LLM不可用，使用关键词规则降级模式")
            return False

    def _generate_summary_fallback(self, text: str) -> str:
        """降级：基于关键词生成文档摘要"""
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        if not lines:
            return "需求文档摘要（基于关键词分析）"

        keywords = self._extract_keywords(text)
        summary_parts = []
        if keywords.get('modules'):
            summary_parts.append(f"涉及模块：{', '.join(keywords['modules'][:5])}")
        if keywords.get('actions'):
            summary_parts.append(f"核心功能：{', '.join(keywords['actions'][:5])}")
        if keywords.get('entities'):
            summary_parts.append(f"核心实体：{', '.join(keywords['entities'][:5])}")

        return "；".join(summary_parts) if summary_parts else f"需求文档，共{len(lines)}行内容"

    def _extract_explicit_needs_fallback(self, text: str) -> List[AnalyzedNeed]:
        """降级：基于关键词提取显性需求"""
        keywords = self._extract_keywords(text)
        needs = []
        idx = 0

        for action in keywords.get('actions', []):
            idx += 1
            needs.append(AnalyzedNeed(
                need_id=f"EXP-{idx:03d}",
                description=f"功能需求：{action}",
                need_type=NeedType.EXPLICIT,
                priority="P1" if idx <= 3 else "P2",
                related_modules=keywords.get('modules', ['未分类']),
                risks=["功能实现不符合预期"],
                acceptance_criteria=[f"成功执行{action}操作"],
                dependencies=[],
                test_points=[f"正常{action}流程", f"{action}参数校验", f"{action}结果验证"]
            ))

        if not needs:
            needs.append(AnalyzedNeed(
                need_id="EXP-001",
                description=f"核心功能需求：{text[:100]}",
                need_type=NeedType.EXPLICIT,
                priority="P0",
                related_modules=["核心模块"],
                risks=["需求理解偏差"],
                acceptance_criteria=["功能按预期工作"],
                test_points=["正常流程", "参数校验", "结果验证"]
            ))

        return needs

    def _infer_implicit_needs_fallback(
        self, text: str, explicit_needs: List[AnalyzedNeed]
    ) -> List[AnalyzedNeed]:
        """降级：基于规则推断隐性需求"""
        implicit = []
        idx = 0

        patterns = [
            ("数据持久化", "所有数据操作需持久化存储，确保数据不丢失", ["数据一致性", "数据完整性"]),
            ("输入校验", "所有用户输入必须进行前端和后端双重校验", ["SQL注入", "XSS攻击"]),
            ("操作反馈", "所有用户操作需要明确的反馈提示（成功/失败/进行中）", ["用户体验差"]),
            ("权限控制", "不同角色用户应具有不同的操作权限", ["越权操作"]),
            ("日志记录", "关键操作需要记录操作日志，用于审计追溯", ["无法追溯"]),
            ("并发控制", "支持多用户同时操作，避免数据冲突", ["数据覆盖", "死锁"]),
            ("异常处理", "系统异常时提供友好的错误提示和降级方案", ["系统崩溃"]),
        ]

        for desc, detail, risks in patterns:
            idx += 1
            implicit.append(AnalyzedNeed(
                need_id=f"IMP-{idx:03d}",
                description=f"隐性需求（{desc}）：{detail}",
                need_type=NeedType.IMPLICIT,
                priority="P2",
                related_modules=["通用"],
                risks=risks,
                acceptance_criteria=[f"{desc}功能正常"],
                test_points=[f"{desc}-正常场景", f"{desc}-异常场景", f"{desc}-边界情况"]
            ))

        return implicit

    def _analyze_boundaries_fallback(
        self, text: str, explicit_needs: List[AnalyzedNeed]
    ) -> List[AnalyzedNeed]:
        """降级：基于规则分析边界条件"""
        boundaries = []
        idx = 0

        for need in explicit_needs[:5]:
            idx += 1
            boundaries.append(AnalyzedNeed(
                need_id=f"BND-{idx:03d}",
                description=f"边界条件：{need.description[:50]}的输入边界值测试",
                need_type=NeedType.BOUNDARY,
                priority=need.priority,
                related_modules=need.related_modules,
                risks=["边界值溢出", "数据截断"],
                acceptance_criteria=["边界值处理正确"],
                test_points=["最小值-1", "最小值", "最小值+1", "最大值-1", "最大值", "最大值+1"]
            ))

        return boundaries

    def _identify_exceptions_fallback(self, text: str) -> List[AnalyzedNeed]:
        """降级：基于规则识别异常场景"""
        exceptions = [
            ("网络异常", "网络超时或断网时的系统行为", "P2", ["网络连接失败", "请求超时"]),
            ("服务异常", "后端服务不可用（500错误）时的降级处理", "P1", ["服务中断", "数据丢失"]),
            ("数据异常", "输入数据格式错误、必填字段缺失的处理", "P1", ["数据不一致", "系统崩溃"]),
            ("权限异常", "未登录或权限不足时的访问控制", "P1", ["越权访问", "数据泄露"]),
            ("并发异常", "并发操作导致的数据冲突处理", "P2", ["数据覆盖", "死锁"]),
            ("资源异常", "磁盘空间不足或内存溢出时的处理", "P2", ["系统不可用"]),
        ]

        result = []
        for idx, (desc, detail, priority, risks) in enumerate(exceptions, 1):
            result.append(AnalyzedNeed(
                need_id=f"EXC-{idx:03d}",
                description=f"异常场景（{desc}）：{detail}",
                need_type=NeedType.EXCEPTION,
                priority=priority,
                related_modules=["通用"],
                risks=risks,
                acceptance_criteria=[f"{desc}时系统行为符合预期"],
                test_points=[f"{desc}-触发条件", f"{desc}-恢复验证", f"{desc}-用户提示"]
            ))

        return result

    def _extract_non_functional_fallback(self, text: str) -> List[AnalyzedNeed]:
        """降级：基于规则挖掘非功能性需求"""
        nfr = [
            ("性能要求", "系统响应时间应在合理范围内（页面加载<3秒，API响应<500ms）", "P2",
             ["用户体验差", "系统不可用"], ["响应时间<3秒", "并发100用户正常运行"]),
            ("安全要求", "敏感数据加密存储，接口防SQL注入和XSS攻击", "P1",
             ["数据泄露", "安全漏洞"], ["敏感数据加密", "输入参数校验"]),
            ("兼容性要求", "支持主流浏览器（Chrome/Firefox/Edge）和常见分辨率", "P2",
             ["用户流失"], ["主流浏览器正常显示", "响应式布局"]),
            ("可靠性要求", "系统7x24小时可用，关键数据定期备份", "P1",
             ["数据丢失", "业务中断"], ["系统可用性>99.5%", "数据备份验证"]),
            ("可维护性要求", "代码结构清晰，日志记录完善，便于问题定位", "P2",
             ["维护成本高"], ["日志完整", "错误可追溯"]),
        ]

        result = []
        for idx, (desc, detail, priority, risks, acceptance) in enumerate(nfr, 1):
            result.append(AnalyzedNeed(
                need_id=f"NFR-{idx:03d}",
                description=f"非功能性需求（{desc}）：{detail}",
                need_type=NeedType.NON_FUNCTIONAL,
                priority=priority,
                related_modules=["全局"],
                risks=risks,
                acceptance_criteria=acceptance,
                test_points=[f"{desc}-指标验证", f"{desc}-压力测试", f"{desc}-边界测试"]
            ))

        return result

    def _perform_global_analysis_fallback(
        self, text: str, explicit_needs: List[AnalyzedNeed]
    ) -> Dict[str, List[str]]:
        """降级：基于关键词进行全局分析"""
        keywords = self._extract_keywords(text)
        modules = keywords.get('modules', [])
        first_module = modules[0] if modules else '系统'

        return {
            "system_boundaries": ["用户输入层", "业务逻辑层", "数据存储层"],
            "key_entities": keywords.get('entities', ['用户', '订单', '数据']),
            "data_flows": [f"用户输入 → {first_module} → 数据存储"],
            "integration_points": ["前端API调用", "后端服务", "数据库"],
            "constraints": ["输入校验", "权限控制", "数据一致性"],
            "assumptions": ["用户已认证", "网络连接正常", "数据格式正确"]
        }

    def _extract_keywords(self, text: str) -> Dict[str, List[str]]:
        """从文本中提取关键词"""
        import re

        modules = []
        actions = []
        entities = []

        module_patterns = [
            r'(?:模块|功能|系统)[：:]\s*([^\n，。]+)',
            r'([^\s，。]{2,6}(?:模块|管理|系统|平台|服务))',
        ]
        action_patterns = [
            r'(?:需要|要求|实现|完成|支持|提供|进行|执行)([^\n，。]{4,20})',
            r'([^\s，。]{2,4}(?:登录|注册|查询|搜索|添加|删除|修改|导出|导入|支付|下单|审核|发布|上传|下载|发送|接收))',
        ]
        entity_patterns = [
            r'(?:用户|订单|商品|课程|项目|任务|文件|数据|记录|账号|密码|邮件|手机|角色|权限)',
        ]

        for pattern in module_patterns:
            matches = re.findall(pattern, text)
            modules.extend([m.strip() for m in matches if len(m.strip()) >= 2])

        for pattern in action_patterns:
            matches = re.findall(pattern, text)
            actions.extend([m.strip() for m in matches if len(m.strip()) >= 2])

        for pattern in entity_patterns:
            matches = re.findall(pattern, text)
            entities.extend(matches)

        return {
            'modules': list(dict.fromkeys(modules))[:10],
            'actions': list(dict.fromkeys(actions))[:10],
            'entities': list(dict.fromkeys(entities))[:10],
        }