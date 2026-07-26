"""
主流程编排器
串联所有Agent完成从需求到测试用例生成的完整流程
"""
from typing import Any, Dict, List, Optional
from uuid import uuid4
from datetime import datetime

from agents.requirement import RequirementParserAgent
from agents.testcase import TestGeneratorAgent
from agents.testcase.comprehensive_test_generator import (
    IntegrationTestGeneratorAgent,
    SystemTestGeneratorAgent,
    RegressionTestGeneratorAgent,
    PerformanceTestGeneratorAgent,
    SecurityTestGeneratorAgent,
    CompatibilityTestGeneratorAgent,
    SmokeTestGeneratorAgent,
    UsabilityTestGeneratorAgent,
    ExploratoryTestGeneratorAgent,
    ComprehensiveTestGeneratorAgent
)
from agents.bug import BugCorrelatorAgent
from agents.change import ChangeDetectionAgent
from orchestrator.workflow_state import (
    WorkflowState, WorkflowConfig, WorkflowResult,
    WorkflowStatus, WorkflowStage, StageStatus
)
from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.base import TestCaseType
from data import get_database
from utils.logger import get_logger

logger = get_logger(__name__)


class MainOrchestrator:
    """
    主流程编排器
    
    串联需求解析、用例生成、BUG关联、变更检测等Agent
    提供完整的测试用例生成流程
    """
    
    def __init__(self, config: Optional[WorkflowConfig] = None):
        """
        初始化编排器
        
        Args:
            config: 工作流配置
        """
        self.config = config or WorkflowConfig()
        
        # 初始化Agent
        self._parser_agent = RequirementParserAgent()
        self._generator_agent = TestGeneratorAgent()
        self._bug_correlator = BugCorrelatorAgent()
        self._change_detector = ChangeDetectionAgent()
        
        # 初始化综合测试用例生成Agent
        self._integration_agent = IntegrationTestGeneratorAgent()
        self._system_agent = SystemTestGeneratorAgent()
        self._regression_agent = RegressionTestGeneratorAgent()
        self._performance_agent = PerformanceTestGeneratorAgent()
        self._security_agent = SecurityTestGeneratorAgent()
        self._compatibility_agent = CompatibilityTestGeneratorAgent()
        self._smoke_agent = SmokeTestGeneratorAgent()
        self._usability_agent = UsabilityTestGeneratorAgent()
        self._exploratory_agent = ExploratoryTestGeneratorAgent()
        self._comprehensive_agent = ComprehensiveTestGeneratorAgent()
    
    def execute_full_workflow(
        self,
        requirement_text: Optional[str] = None,
        requirement_id: Optional[str] = None,
        file_path: Optional[str] = None,
        project_id: Optional[str] = None,
        historical_bugs: Optional[List[Any]] = None,
        previous_requirement: Optional[Requirement] = None
    ) -> WorkflowResult:
        """
        执行完整工作流
        
        完整流程：
        1. 需求解析 -> Requirement对象
        2. 用例生成 -> TestCase列表
        3. BUG关联 -> 异常TestCase列表
        4. (可选) 变更检测 -> 标记受影响的TestCase
        
        Args:
            requirement_text: 需求文本
            requirement_id: 已有需求ID（用于关联已有需求）
            file_path: 需求文件路径
            project_id: 项目ID
            historical_bugs: 历史BUG列表
            previous_requirement: 历史需求版本（用于变更检测）
        
        Returns:
            工作流执行结果
        """
        # 创建工作流状态
        workflow_id = f"WF-{uuid4().hex[:8].upper()}"
        state = WorkflowState(workflow_id=workflow_id, project_id=project_id)
        
        logger.info(f"开始执行工作流 {workflow_id}")
        state.start()
        
        try:
            # ===== 阶段1: 需求解析 =====
            if self.config.enable_parsing:
                state.current_stage = WorkflowStage.PARSING
                state.parsing_stage.start()
                
                requirement = self._execute_parsing(
                    requirement_text=requirement_text,
                    requirement_id=requirement_id,
                    file_path=file_path
                )
                
                if not requirement:
                    raise ValueError("需求解析失败")
                
                state.requirement = requirement
                state.requirement_id = requirement.requirement_id
                state.parsing_stage.complete({
                    "function_points_count": len(requirement.function_points),
                    "business_rules_count": len(requirement.business_rules)
                })
                logger.info(f"需求解析完成: {requirement.requirement_id}")
            
            # ===== 阶段2: 用例生成 =====
            if self.config.enable_generation:
                state.current_stage = WorkflowStage.GENERATING
                state.generating_stage.start()
                
                test_cases, metrics = self._execute_generation(
                    requirement=state.requirement
                )
                
                state.test_cases = test_cases
                state.generating_stage.complete({
                    "test_cases_count": len(test_cases),
                    **metrics
                })
                logger.info(f"用例生成完成: {len(test_cases)}个用例")
            
            # ===== 阶段3: BUG关联 =====
            if self.config.enable_bug_correlation and historical_bugs:
                state.current_stage = WorkflowStage.BUG_CORRELATING
                state.bug_correlating_stage.start()
                
                exception_cases, similar_bugs, bug_metrics = self._execute_bug_correlation(
                    requirement=state.requirement,
                    historical_bugs=historical_bugs
                )
                
                state.exception_cases = exception_cases
                state.similar_bugs = similar_bugs
                state.bug_correlating_stage.complete(bug_metrics)
                logger.info(f"BUG关联完成: {len(exception_cases)}个异常用例, {len(similar_bugs)}个相似BUG")
            
            # ===== 阶段4: 变更检测 =====
            if self.config.enable_change_detection and previous_requirement:
                state.current_stage = WorkflowStage.CHANGE_DETECTING
                state.change_detecting_stage.start()
                
                change_result = self._execute_change_detection(
                    requirement=state.requirement,
                    previous_requirement=previous_requirement,
                    project_id=project_id
                )
                
                state.change_result = change_result
                state.change_detecting_stage.complete({
                    "changes_count": len(change_result.get("changes", [])),
                    "affected_count": len(change_result.get("affected_test_cases", []))
                })
                logger.info(f"变更检测完成: 检测到{len(change_result.get('changes', []))}处变更")
            
            # ===== 阶段5: 最终处理 =====
            state.current_stage = WorkflowStage.FINALIZING
            state.finalizing_stage.start()
            
            self._execute_finalization(state)
            
            state.finalizing_stage.complete()
            
            # 完成工作流
            state.complete()
            
            logger.info(f"工作流 {workflow_id} 执行完成")
            
            return self._build_result(state)
        
        except Exception as e:
            error_msg = str(e)
            logger.error(f"工作流执行失败: {error_msg}", exc_info=True)
            state.fail(error_msg, state.current_stage)
            return self._build_result(state, error=error_msg)
    
    def execute_parsing_only(
        self,
        requirement_text: Optional[str] = None,
        file_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        仅执行需求解析
        
        Args:
            requirement_text: 需求文本
            file_path: 需求文件路径
        
        Returns:
            解析结果
        """
        state = WorkflowState(
            workflow_id=f"WF-{uuid4().hex[:8].upper()}",
            current_stage=WorkflowStage.PARSING
        )
        state.parsing_stage.start()
        
        try:
            requirement = self._execute_parsing(
                requirement_text=requirement_text,
                file_path=file_path
            )
            
            state.requirement = requirement
            state.parsing_stage.complete({
                "function_points_count": len(requirement.function_points)
            })
            
            return {
                "success": True,
                "requirement": requirement,
                "metrics": state.parsing_stage.metrics
            }
        
        except Exception as e:
            state.parsing_stage.fail(str(e))
            return {"success": False, "error": str(e)}
    
    def execute_generation_only(
        self,
        requirement: Requirement,
        test_methods: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        仅执行用例生成
        
        Args:
            requirement: 需求对象
            test_methods: 测试方法列表
        
        Returns:
            生成结果
        """
        state = WorkflowState(
            workflow_id=f"WF-{uuid4().hex[:8].upper()}",
            current_stage=WorkflowStage.GENERATING
        )
        state.generating_stage.start()
        
        try:
            # 更新配置中的测试方法
            if test_methods:
                original_methods = self.config.test_methods
                self.config.test_methods = test_methods
            
            test_cases, metrics = self._execute_generation(requirement)
            
            state.test_cases = test_cases
            state.generating_stage.complete({
                "test_cases_count": len(test_cases),
                **metrics
            })
            
            # 恢复原始配置
            if test_methods:
                self.config.test_methods = original_methods
            
            return {
                "success": True,
                "test_cases": test_cases,
                "metrics": state.generating_stage.metrics
            }
        
        except Exception as e:
            state.generating_stage.fail(str(e))
            return {"success": False, "error": str(e)}
    
    def execute_comprehensive_generation(
        self,
        requirement: Requirement,
        test_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        执行综合测试用例生成，支持多种测试类型
        
        Args:
            requirement: 需求对象
            test_types: 测试类型列表（如["集成测试", "系统测试", "回归测试"]）
        
        Returns:
            生成结果
        """
        # 转换测试类型字符串为枚举
        test_type_enums = []
        for type_str in test_types or []:
            try:
                test_type_enums.append(TestCaseType(type_str))
            except ValueError:
                logger.warning(f"未知的测试类型: {type_str}")
        
        if not test_type_enums:
            # 默认生成所有类型
            test_type_enums = list(TestCaseType)
        
        results = {}
        all_test_cases = []
        exploratory_guidance = None
        
        for test_type in test_type_enums:
            try:
                if test_type == TestCaseType.INTEGRATION:
                    result = self._integration_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.SYSTEM:
                    result = self._system_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.REGRESSION:
                    result = self._regression_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.PERFORMANCE:
                    result = self._performance_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.SECURITY:
                    result = self._security_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.COMPATIBILITY:
                    result = self._compatibility_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.SMOKE:
                    result = self._smoke_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.USABILITY:
                    result = self._usability_agent.execute({"requirement": requirement})
                elif test_type == TestCaseType.EXPLORATORY:
                    result = self._exploratory_agent.execute({"requirement": requirement})
                    if result.is_success():
                        exploratory_guidance = result.data.get("guidance")
                        results[test_type.value] = result.data
                    continue
                elif test_type == TestCaseType.UI:
                    # UI测试用例在原有生成器中处理
                    continue
                elif test_type == TestCaseType.API:
                    # API测试用例在原有生成器中处理
                    continue
                elif test_type == TestCaseType.UNIT:
                    # 单元测试用例在原有生成器中处理
                    continue
                elif test_type == TestCaseType.E2E:
                    # E2E测试用例在原有生成器中处理
                    continue
                else:
                    continue
                
                if result.is_success():
                    results[test_type.value] = result.data
                    test_cases = result.data.get("test_cases", [])
                    all_test_cases.extend(test_cases)
                    logger.info(f"生成{test_type.value}用例: {len(test_cases)}个")
                else:
                    logger.warning(f"生成{test_type.value}用例失败: {result.error}")
            
            except Exception as e:
                logger.error(f"生成{test_type.value}用例异常: {str(e)}")
        
        # 保存测试用例
        if all_test_cases:
            try:
                db = get_database()
                session = db.get_session()
                for test_case in all_test_cases:
                    self._save_test_case(session, test_case)
                session.commit()
                logger.info(f"已保存 {len(all_test_cases)} 个测试用例")
                session.close()
            except Exception as e:
                logger.error(f"保存测试用例失败: {str(e)}")
        
        return {
            "success": True,
            "results": results,
            "all_test_cases": all_test_cases,
            "exploratory_guidance": exploratory_guidance,
            "metrics": {
                "total_cases": len(all_test_cases),
                "generated_types": len(results),
                "types": list(results.keys())
            }
        }
    
    def execute_workflow_from_requirement(
        self,
        requirement_id: str,
        enable_bug_correlation: bool = True,
        enable_change_detection: bool = True
    ) -> WorkflowResult:
        """
        从已有需求执行工作流
        
        Args:
            requirement_id: 需求ID
            enable_bug_correlation: 是否启用BUG关联
            enable_change_detection: 是否启用变更检测
        
        Returns:
            工作流结果
        """
        # 获取需求
        db = get_database()
        session = db.get_session()
        
        try:
            from data import RequirementModel
            req_model = session.query(RequirementModel).filter(
                RequirementModel.requirement_id == requirement_id
            ).first()
            
            if not req_model:
                return WorkflowResult(
                    workflow_id="",
                    status=WorkflowStatus.FAILED,
                    requirement_id=requirement_id,
                    total_test_cases=0,
                    test_cases_by_method={},
                    exception_cases_count=0,
                    similar_bugs_count=0,
                    total_duration=None,
                    stage_durations={},
                    errors=[f"需求 {requirement_id} 不存在"]
                )
            
            # 转换为领域模型
            from services import get_requirement_service
            req_service = get_requirement_service()
            requirement = req_service._convert_to_domain(req_model)
            
            # 获取历史版本（如果有）
            previous_requirement = None
            if enable_change_detection:
                previous_model = session.query(RequirementModel).filter(
                    RequirementModel.requirement_id == requirement_id
                ).order_by(RequirementModel.version.desc()).offset(1).first()
                
                if previous_model:
                    previous_requirement = req_service._convert_to_domain(previous_model)
            
            # 获取历史BUG
            historical_bugs = []
            if enable_bug_correlation:
                from data import BugModel
                bug_models = session.query(BugModel).filter(
                    BugModel.module == requirement.module
                ).all()
                
                bug_service = get_requirement_service()  # 复用
                historical_bugs = bug_models  # 传入原始模型
            
            # 更新配置
            self.config.enable_change_detection = enable_change_detection
            self.config.enable_bug_correlation = enable_bug_correlation
            
            # 执行工作流
            return self.execute_full_workflow(
                requirement=requirement,
                historical_bugs=historical_bugs,
                previous_requirement=previous_requirement
            )
        
        finally:
            session.close()
    
    def _execute_parsing(
        self,
        requirement_text: Optional[str] = None,
        requirement_id: Optional[str] = None,
        file_path: Optional[str] = None
    ) -> Requirement:
        """执行需求解析"""
        input_data = {}
        
        if requirement_id:
            input_data["requirement_id"] = requirement_id
        elif requirement_text:
            input_data["text"] = requirement_text
        elif file_path:
            input_data["file_path"] = file_path
        else:
            raise ValueError("必须提供requirement_text、requirement_id或file_path之一")
        
        result = self._parser_agent.run(input_data)
        
        if not result.is_success():
            raise ValueError(f"需求解析失败: {result.error}")
        
        return result.data["requirement"]
    
    def _execute_generation(
        self,
        requirement: Requirement
    ) -> tuple:
        """执行用例生成"""
        # 转换测试方法字符串为枚举
        from core.models.base import TestMethod
        
        test_methods = []
        for method_str in self.config.test_methods:
            try:
                method = TestMethod(method_str)
                test_methods.append(method)
            except ValueError:
                logger.warning(f"未知的测试方法: {method_str}")
        
        result = self._generator_agent.run(
            {"requirement": requirement},
            test_methods=test_methods,
            priority_filter=self.config.priority_filter
        )
        
        if not result.is_success():
            raise ValueError(f"用例生成失败: {result.error}")
        
        test_cases = result.data["test_cases"]
        metrics = result.metrics
        
        return test_cases, metrics
    
    def _execute_bug_correlation(
        self,
        requirement: Requirement,
        historical_bugs: List[Any]
    ) -> tuple:
        """执行BUG关联"""
        result = self._bug_correlator.run(
            {"requirement": requirement, "historical_bugs": historical_bugs}
        )
        
        if not result.is_success():
            logger.warning(f"BUG关联失败: {result.error}")
            return [], [], {}
        
        exception_cases = result.data.get("exception_test_cases", [])
        similar_bugs = result.data.get("similar_bugs", [])
        metrics = result.metrics
        
        return exception_cases, similar_bugs, metrics
    
    def _execute_change_detection(
        self,
        requirement: Requirement,
        previous_requirement: Requirement,
        project_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """执行变更检测"""
        result = self._change_detector.execute(
            {
                "requirement": requirement,
                "previous_requirement": previous_requirement,
                "project_id": project_id
            }
        )
        
        if result.is_success():
            return result.data
        else:
            logger.warning(f"变更检测失败: {result.error}")
            return {"changes": [], "affected_test_cases": [], "impact_analysis": {}}
    
    def _execute_finalization(self, state: WorkflowState):
        """执行最终处理：保存数据到数据库"""
        try:
            db = get_database()
            session = db.get_session()
            
            # 保存测试用例
            for test_case in state.test_cases:
                self._save_test_case(session, test_case)
            
            # 保存异常测试用例
            for test_case in state.exception_cases:
                self._save_test_case(session, test_case)
            
            session.commit()
            logger.info(f"已保存 {len(state.test_cases) + len(state.exception_cases)} 个测试用例")
        
        except Exception as e:
            logger.error(f"保存测试用例失败: {str(e)}")
            session.rollback()
    
    def _save_test_case(self, session, test_case: TestCase):
        """保存单个测试用例到数据库"""
        from data import TestCaseModel
        from uuid import uuid4
        
        # 检查是否已存在
        existing = session.query(TestCaseModel).filter(
            TestCaseModel.test_id == test_case.test_id
        ).first()
        
        if existing:
            # 更新
            for key, value in test_case.model_dump().items():
                if hasattr(existing, key) and value is not None:
                    setattr(existing, key, value)
        else:
            # 创建
            tc_model = TestCaseModel(
                id=str(uuid4()),
                test_id=test_case.test_id or f"TC-{uuid4().hex[:8].upper()}",
                title=test_case.title,
                description=test_case.description,
                module=test_case.module,
                requirement_id=test_case.requirement_id,
                project_id=test_case.project_id,
                test_method=test_case.test_method.value if hasattr(test_case.test_method, 'value') else test_case.test_method,
                priority=test_case.priority.value if hasattr(test_case.priority, 'value') else test_case.priority,
                status="generated",
                steps=[s.model_dump() for s in test_case.steps] if test_case.steps else [],
                expected_result=test_case.expected_result,
                test_data=test_case.test_data.model_dump() if test_case.test_data else {},
                tags=test_case.tags or []
            )
            session.add(tc_model)
    
    def _build_result(self, state: WorkflowState, error: Optional[str] = None) -> WorkflowResult:
        """构建工作流结果"""
        # 统计用例数量
        total_cases = len(state.test_cases) + len(state.exception_cases)
        
        test_cases_by_method = {}
        for tc in state.test_cases:
            method = tc.test_method.value if hasattr(tc.test_method, 'value') else str(tc.test_method)
            test_cases_by_method[method] = test_cases_by_method.get(method, 0) + 1
        
        # 风险评估
        risk_level = None
        risk_factors = []
        
        if state.similar_bugs:
            high_severity_count = sum(
                1 for item in state.similar_bugs
                if hasattr(item.get("bug"), "severity") and 
                item.get("bug").severity in ["critical", "blocker"]
            )
            if high_severity_count >= 3:
                risk_level = "高"
                risk_factors.append(f"存在{high_severity_count}个高严重程度BUG")
            elif high_severity_count > 0:
                risk_level = "中"
                risk_factors.append(f"存在{high_severity_count}个高严重程度BUG")
        
        # 变更检测
        change_detected = False
        affected_count = 0
        if state.change_result:
            changes = state.change_result.get("changes", [])
            if changes:
                change_detected = True
                affected_count = len(state.change_result.get("affected_test_cases", []))
        
        return WorkflowResult(
            workflow_id=state.workflow_id,
            status=state.status,
            requirement_id=state.requirement_id,
            total_test_cases=total_cases,
            test_cases_by_method=test_cases_by_method,
            exception_cases_count=len(state.exception_cases),
            similar_bugs_count=len(state.similar_bugs),
            risk_level=risk_level,
            risk_factors=risk_factors,
            change_detected=change_detected,
            affected_test_cases_count=affected_count,
            total_duration=state.get_total_duration(),
            stage_durations={
                "parsing": state.parsing_stage.get_duration() or 0,
                "generating": state.generating_stage.get_duration() or 0,
                "bug_correlating": state.bug_correlating_stage.get_duration() or 0,
                "change_detecting": state.change_detecting_stage.get_duration() or 0,
                "finalizing": state.finalizing_stage.get_duration() or 0
            },
            errors=[error] if error else [],
            test_cases=state.test_cases + state.exception_cases,
            similar_bugs=state.similar_bugs
        )


# 单例实例
_orchestrator = None


def get_orchestrator(config: Optional[WorkflowConfig] = None) -> MainOrchestrator:
    """获取编排器实例"""
    global _orchestrator
    if _orchestrator is None or config is not None:
        _orchestrator = MainOrchestrator(config)
    return _orchestrator