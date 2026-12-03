"""
BUG关联Agent
基于需求和历史BUG数据，关联相关BUG并补充异常测试场景
"""
from typing import Any, Dict, List, Optional, Set
from datetime import datetime
import json

from agents.base import BaseAgent, AgentResult
from integrations.llm import get_llm_client, get_prompt_manager
from core.models.requirement import Requirement
from core.models.bug import Bug
from core.models.base import BugSeverity
from core.models.testcase import TestCase, TestMethod, Priority
from core.models.base import TestStep
from utils.logger import get_logger

logger = get_logger(__name__)


class BugCorrelatorAgent(BaseAgent):
    """
    BUG关联Agent
    
    根据需求关联历史BUG，补充异常测试场景
    """
    
    def __init__(self):
        super().__init__(
            name="bug_correlator",
            description="关联历史BUG，补充异常测试场景",
            max_retries=3,
            timeout=120
        )
        self._prompt_manager = get_prompt_manager()

    @property
    def _llm_client(self):
        """按调用时解析客户端：Service 为模块级单例，若在 __init__ 里捕获，会把首个请求用户的模型配置泄漏给后续所有用户"""
        return get_llm_client()
    
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据
        
        Args:
            input_data: 输入数据
        
        Returns:
            验证是否通过
        """
        if isinstance(input_data, dict):
            if "requirement" in input_data:
                return True
            if "text" in input_data:
                return True
        
        if isinstance(input_data, Requirement):
            return True
        
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        执行BUG关联
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        # 提取requirement和historical_bugs
        if isinstance(input_data, Requirement):
            requirement = input_data
            historical_bugs = kwargs.get("historical_bugs", [])
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
            historical_bugs = input_data.get("historical_bugs", [])
        else:
            return AgentResult.failure("无效的输入数据类型")
        
        if not requirement:
            return AgentResult.failure("未提供有效的需求对象")
        
        self._context.add_step("start_correlation", {
            "requirement_id": requirement.req_id,
            "historical_bugs_count": len(historical_bugs)
        })
        
        try:
            # Step 1: 查找相似BUG
            similar_bugs = self._find_similar_bugs(requirement, historical_bugs)
            self._context.add_step("find_similar_bugs", {
                "count": len(similar_bugs)
            })
            
            # Step 2: 分析BUG根因
            bug_analysis = self._analyze_bug_patterns(similar_bugs)
            self._context.add_step("analyze_patterns", {
                "patterns_count": len(bug_analysis.get("patterns", []))
            })
            
            # Step 3: 生成异常测试用例
            exception_cases = self._generate_exception_test_cases(
                requirement, 
                similar_bugs, 
                bug_analysis
            )
            self._context.add_step("generate_exception_cases", {
                "count": len(exception_cases)
            })
            
            # Step 4: 评估风险
            risk_assessment = self._assess_risk(requirement, similar_bugs, bug_analysis)
            self._context.add_step("risk_assessment", risk_assessment)
            
            return AgentResult.success(
                data={
                    "requirement_id": requirement.req_id,
                    "similar_bugs": similar_bugs,
                    "bug_analysis": bug_analysis,
                    "exception_test_cases": exception_cases,
                    "risk_assessment": risk_assessment
                },
                metrics={
                    "similar_bugs_count": len(similar_bugs),
                    "exception_cases_count": len(exception_cases),
                    "risk_level": risk_assessment.get("risk_level", "unknown")
                }
            )
        
        except Exception as e:
            logger.opt(exception=True).error(f"BUG关联失败: {str(e)}")
            return AgentResult.failure(f"BUG关联失败: {str(e)}")
    
    def _find_similar_bugs(
        self,
        requirement: Requirement,
        historical_bugs: List[Bug]
    ) -> List[Dict[str, Any]]:
        """
        查找相似BUG
        
        Args:
            requirement: 需求对象
            historical_bugs: 历史BUG列表
        
        Returns:
            相似BUG列表
        """
        if not historical_bugs:
            return []
        
        try:
            # 构建查询文本
            query_text = f"""
需求：{requirement.title}
功能点：{', '.join([fp.name for fp in requirement.function_points])}
业务规则：{', '.join(str(r) for r in requirement.business_rules)}
"""
            
            # 格式化历史BUG
            bugs_text = []
            for bug in historical_bugs:
                bug_info = f"""
BUG编号: {bug.bug_id}
标题: {bug.title}
描述: {bug.description}
模块: {bug.module}
"""
                bugs_text.append(bug_info)
            
            bugs_str = "\n".join(bugs_text)
            
            # 调用LLM查找相似BUG
            template = self._prompt_manager.get("bug_similarity_search")
            
            if template:
                formatted = template.format(
                    query_bug=query_text,
                    historical_bugs=bugs_str
                )
                result = self._llm_client.generate(formatted)
                
                import json
                try:
                    similarity_data = json.loads(result)
                    similar_bugs = similarity_data.get("similar_bugs", [])
                    
                    # 映射到实际的Bug对象
                    bug_map = {bug.bug_id: bug for bug in historical_bugs}
                    result = []
                    
                    for sb in similar_bugs:
                        bug_id = sb.get("bug_id")
                        if bug_id in bug_map:
                            result.append({
                                "bug": bug_map[bug_id],
                                "similarity_score": sb.get("similarity_score", 0),
                                "similarity_reasons": sb.get("similarity_reasons", []),
                                "lessons_learned": sb.get("lessons_learned", "")
                            })
                    
                    return result
                except json.JSONDecodeError:
                    logger.warning("相似BUG解析失败，使用关键词匹配")
            
        except Exception as e:
            logger.warning(f"查找相似BUG失败: {str(e)}")
        
        # 回退：使用关键词匹配
        return self._keyword_match_bugs(requirement, historical_bugs)
    
    def _keyword_match_bugs(
        self,
        requirement: Requirement,
        historical_bugs: List[Bug]
    ) -> List[Dict[str, Any]]:
        """
        使用关键词匹配BUG
        
        Args:
            requirement: 需求对象
            historical_bugs: 历史BUG列表
        
        Returns:
            匹配的BUG列表
        """
        # 提取关键词
        keywords = set()
        
        for fp in requirement.function_points:
            keywords.update(fp.name.split())
            keywords.update(fp.description.split())
        
        for rule in requirement.business_rules:
            keywords.update(str(rule).split())
        
        # 匹配BUG
        results = []
        for bug in historical_bugs:
            score = 0
            matched_keywords = []
            
            bug_text = f"{bug.title} {bug.description}".lower()
            
            for keyword in keywords:
                keyword_lower = keyword.lower()
                if keyword_lower in bug_text:
                    score += 1
                    matched_keywords.append(keyword)
            
            if score > 0:
                # 归一化得分
                similarity_score = min(score / max(len(keywords), 1) * 2, 1.0)
                
                results.append({
                    "bug": bug,
                    "similarity_score": similarity_score,
                    "similarity_reasons": matched_keywords[:5],
                    "lessons_learned": "基于关键词匹配"
                })
        
        # 按相似度排序
        results.sort(key=lambda x: x["similarity_score"], reverse=True)
        
        return results[:10]  # 最多返回10个
    
    def _analyze_bug_patterns(
        self,
        similar_bugs: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        分析BUG模式
        
        Args:
            similar_bugs: 相似BUG列表
        
        Returns:
            分析结果
        """
        if not similar_bugs:
            return {"patterns": [], "summary": ""}
        
        try:
            # 提取BUG信息
            bug_summaries = []
            for item in similar_bugs:
                bug = item["bug"]
                bug_summaries.append(f"""
- {bug.title}
  类型: {bug.bug_type.value if bug.bug_type else '未知'}
  严重程度: {bug.severity.value if bug.severity else '未知'}
  根因: {bug.root_cause or '未知'}
""")
            
            # 调用LLM分析模式
            prompt = f"""你是一个专业的测试分析师。请分析以下BUG列表，提取常见的BUG模式和问题类型。

BUG列表：
{''.join(bug_summaries)}

请按以下JSON格式输出分析结果：
{{
    "patterns": [
        {{
            "pattern_name": "模式名称",
            "description": "模式描述",
            "occurrence_count": 出现次数,
            "affected_bugs": ["受影响的BUG编号"],
            "prevention_measures": ["预防措施"]
        }}
    ],
    "summary": "整体分析总结"
}}

只输出JSON。"""
            
            result = self._llm_client.generate(prompt)
            
            import json
            return json.loads(result)
        
        except Exception as e:
            logger.warning(f"BUG模式分析失败: {str(e)}")
            return {"patterns": [], "summary": "分析失败"}
    
    def _generate_exception_test_cases(
        self,
        requirement: Requirement,
        similar_bugs: List[Dict[str, Any]],
        bug_analysis: Dict[str, Any]
    ) -> List[TestCase]:
        """
        基于BUG生成异常测试用例
        
        Args:
            requirement: 需求对象
            similar_bugs: 相似BUG列表
            bug_analysis: BUG分析结果
        
        Returns:
            异常测试用例列表
        """
        test_cases = []
        
        # 1. 基于相似BUG生成测试用例
        for item in similar_bugs[:5]:  # 最多5个
            bug = item["bug"]
            
            case = TestCase(
                test_id=f"EXC-{len(test_cases) + 1:03d}",
                title=f"基于历史BUG的异常测试-{bug.title}",
                module=bug.module or requirement.function_points[0].name if requirement.function_points else "通用",
                test_method=TestMethod.ERROR_GUESSING,
                preconditions=["系统正常登录"],
                steps=self._create_steps_from_bug(bug),
                test_data={
                    "source_bug_id": bug.bug_id,
                    "similarity_score": item["similarity_score"]
                },
                expected_result="系统正确处理异常情况",
                priority=self._convert_severity_to_priority(bug.severity) if bug.severity else Priority.P2,
                exception_scenario=bug.description,
                tags=["基于BUG", "异常测试", bug.module or ""]
            )
            test_cases.append(case)
        
        # 2. 基于BUG模式生成测试用例
        for pattern in bug_analysis.get("patterns", []):
            case = TestCase(
                test_id=f"EXC-{len(test_cases) + 1:03d}",
                title=f"基于BUG模式的测试-{pattern.get('pattern_name', '未命名')}",
                module="通用",
                test_method=TestMethod.ERROR_GUESSING,
                preconditions=["系统正常登录"],
                steps=[
                    TestStep(
                        step_number=1,
                        action=f"模拟{pattern.get('pattern_name', '问题')}场景",
                        expected_result="触发相应的问题"
                    ),
                    TestStep(
                        step_number=2,
                        action="观察系统响应",
                        expected_result="给出友好提示"
                    ),
                    TestStep(
                        step_number=3,
                        action="验证预防措施是否生效",
                        expected_result="预防措施生效"
                    )
                ],
                test_data={"pattern": pattern},
                expected_result="问题被正确处理",
                priority=Priority.P2,
                exception_scenario=pattern.get("description", ""),
                tags=["BUG模式", "预防测试"]
            )
            test_cases.append(case)
        
        # 3. 基于需求异常场景生成测试用例
        for exception in requirement.exception_scenarios:
            case = TestCase(
                test_id=f"EXC-{len(test_cases) + 1:03d}",
                title=f"异常场景测试-{exception}",
                module=exception.split("-")[0] if "-" in exception else "通用",
                test_method=TestMethod.ERROR_GUESSING,
                preconditions=["系统正常登录"],
                steps=[
                    TestStep(step_number=1, action="进入相关功能模块", expected_result="成功进入"),
                    TestStep(step_number=2, action=f"触发异常: {exception}", expected_result="系统正确处理"),
                    TestStep(step_number=3, action="验证错误提示", expected_result="提示清晰合理")
                ],
                test_data={"exception": exception},
                expected_result="异常被正确处理",
                priority=Priority.P1,
                exception_scenario=exception,
                tags=["异常场景", exception]
            )
            test_cases.append(case)
        
        return test_cases
    
    def _create_steps_from_bug(self, bug: Bug) -> List[TestStep]:
        """
        从BUG创建测试步骤
        
        Args:
            bug: BUG对象
        
        Returns:
            测试步骤列表
        """
        steps = []
        
        # 基本步骤
        steps.append(TestStep(
            step_number=1,
            action="进入相关功能模块",
            expected_result="成功进入"
        ))
        
        # 如果有复现步骤，使用复现步骤
        if bug.reproduction_steps:
            for idx, step in enumerate(bug.reproduction_steps[:3], 2):  # 最多3步
                steps.append(TestStep(
                    step_number=idx,
                    action=step,
                    expected_result=""
                ))
        else:
            steps.append(TestStep(
                step_number=2,
                action="按照BUG描述进行操作",
                expected_result="复现BUG"
            ))
        
        steps.append(TestStep(
            step_number=len(steps) + 1,
            action="验证BUG是否修复",
            expected_result="系统正常响应"
        ))
        
        return steps
    
    def _convert_severity_to_priority(self, severity: BugSeverity) -> Priority:
        """
        将严重程度转换为优先级
        
        Args:
            severity: 严重程度
        
        Returns:
            优先级
        """
        mapping = {
            BugSeverity.CRITICAL: Priority.P0,
            BugSeverity.HIGH: Priority.P1,
            BugSeverity.MEDIUM: Priority.P2,
            BugSeverity.LOW: Priority.P3
        }
        return mapping.get(severity, Priority.P2)
    
    def _assess_risk(
        self,
        requirement: Requirement,
        similar_bugs: List[Dict[str, Any]],
        bug_analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        评估风险
        
        Args:
            requirement: 需求对象
            similar_bugs: 相似BUG列表
            bug_analysis: BUG分析结果
        
        Returns:
            风险评估结果
        """
        risk_score = 0
        risk_factors = []
        
        # 1. 历史BUG数量
        if len(similar_bugs) >= 5:
            risk_score += 30
            risk_factors.append("历史BUG数量较多（>=5）")
        elif len(similar_bugs) >= 3:
            risk_score += 20
            risk_factors.append("历史BUG数量中等（3-4）")
        elif len(similar_bugs) > 0:
            risk_score += 10
            risk_factors.append("存在少量历史BUG")
        
        # 2. 高严重程度BUG
        high_severity_count = sum(
            1 for item in similar_bugs 
            if item.get("bug").severity in [BugSeverity.CRITICAL, BugSeverity.HIGH]
        )
        if high_severity_count >= 3:
            risk_score += 30
            risk_factors.append("高严重程度BUG较多")
        elif high_severity_count > 0:
            risk_score += 15
            risk_factors.append(f"存在{high_severity_count}个高严重程度BUG")
        
        # 3. BUG模式复杂度
        patterns_count = len(bug_analysis.get("patterns", []))
        if patterns_count >= 3:
            risk_score += 20
            risk_factors.append("BUG模式复杂")
        elif patterns_count > 0:
            risk_score += 10
            risk_factors.append(f"存在{patterns_count}种BUG模式")
        
        # 4. 异常场景数量
        exception_count = len(requirement.exception_scenarios)
        if exception_count >= 5:
            risk_score += 20
            risk_factors.append("异常场景较多")
        elif exception_count > 0:
            risk_score += 10
            risk_factors.append(f"存在{exception_count}个异常场景")
        
        # 确定风险等级
        if risk_score >= 60:
            risk_level = "高"
        elif risk_score >= 30:
            risk_level = "中"
        else:
            risk_level = "低"
        
        return {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "risk_factors": risk_factors,
            "recommendations": self._generate_recommendations(risk_level, similar_bugs)
        }
    
    def _generate_recommendations(
        self,
        risk_level: str,
        similar_bugs: List[Dict[str, Any]]
    ) -> List[str]:
        """
        生成建议
        
        Args:
            risk_level: 风险等级
            similar_bugs: 相似BUG列表
        
        Returns:
            建议列表
        """
        recommendations = []
        
        if risk_level == "高":
            recommendations.append("建议进行详细的代码审查")
            recommendations.append("建议增加测试轮次")
            recommendations.append("建议重点关注高风险模块")
        
        if len(similar_bugs) > 0:
            recommendations.append("建议参考历史BUG的修复方案")
            recommendations.append("建议复用已有的测试用例")
        
        if risk_level in ["高", "中"]:
            recommendations.append("建议在测试报告中标注风险点")
        
        return recommendations


class BugAnalyzerAgent(BaseAgent):
    """
    BUG分析Agent
    
    深度分析单个BUG，提取关键信息
    """
    
    def __init__(self):
        super().__init__(
            name="bug_analyzer",
            description="深度分析BUG",
            max_retries=3,
            timeout=60
        )
        self._prompt_manager = get_prompt_manager()

    @property
    def _llm_client(self):
        """按调用时解析客户端：Service 为模块级单例，若在 __init__ 里捕获，会把首个请求用户的模型配置泄漏给后续所有用户"""
        return get_llm_client()

    def validate_input(self, input_data: Any) -> bool:
        """验证输入"""
        if isinstance(input_data, Bug):
            return True
        if isinstance(input_data, dict) and "bug" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行BUG分析"""
        if isinstance(input_data, Bug):
            bug = input_data
        elif isinstance(input_data, dict):
            bug = input_data.get("bug")
        else:
            return AgentResult.failure("无效的输入数据")
        
        if not bug:
            return AgentResult.failure("未提供有效的BUG对象")
        
        try:
            # 调用LLM分析BUG
            template = self._prompt_manager.get("bug_analysis")
            
            if template:
                formatted = template.format(
                    bug_title=bug.title,
                    bug_description=bug.description,
                    reproduction_steps="\n".join(bug.reproduction_steps) if bug.reproduction_steps else "无"
                )
                result = self._llm_client.generate(formatted)
                
                import json
                analysis = json.loads(result)
                
                # 更新BUG对象
                bug.bug_type = analysis.get("bug_type", "功能缺陷")
                bug.root_cause = analysis.get("root_cause", "")
                
                return AgentResult.success(
                    data={
                        "bug": bug,
                        "analysis": analysis
                    },
                    metrics={
                        "bug_type": analysis.get("bug_type", "未知")
                    }
                )
            else:
                return AgentResult.success(
                    data={"bug": bug},
                    metrics={}
                )
        
        except Exception as e:
            logger.error(f"BUG分析失败: {str(e)}")
            return AgentResult.failure(f"BUG分析失败: {str(e)}")