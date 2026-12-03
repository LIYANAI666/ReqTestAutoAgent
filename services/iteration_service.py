"""
迭代管理服务

管理三次迭代的完整工作流：需求分析 → 思维导图生成 → 测试用例生成 → 用户反馈 → 优化迭代。
每次迭代都会基于用户反馈进行渐进式质量提升。
"""
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import uuid
import json

from core.models.deep_analysis import (
    DeepAnalysisResult, MindMap, IterationRecord, IterationStatus,
    IterationFeedback, QualityScore, WorkflowResponse
)
from agents.requirement.deep_analyzer_agent import DeepAnalyzerAgent
from services.mind_map_service import MindMapService
from services.test_method_engine import TestMethodEngine
from utils.logger import get_logger

logger = get_logger(__name__)


class IterationManager:
    """
    迭代管理器

    管理三次迭代工作流：
    迭代1: 初始需求分析 → 思维导图生成 → 测试用例生成 → 用户反馈
    迭代2: 基于反馈优化 → 改进思维导图 → 更精准的测试用例 → 用户反馈
    迭代3: 最终优化 → 完整思维导图 → 高质量测试用例 → 最终输出

    每次迭代的核心改进：
    - 迭代1: 广度覆盖（尽可能多地识别需求点）
    - 迭代2: 深度优化（基于反馈补充遗漏，提升准确性）
    - 迭代3: 精炼完善（检查边界条件、异常场景，确保完整性）
    """

    MAX_ITERATIONS = 3

    def __init__(self):
        self._analyzer = DeepAnalyzerAgent()
        self._mindmap_service = MindMapService()
        self._test_engine = TestMethodEngine()
        self._iterations: Dict[str, List[IterationRecord]] = {}

    def start_workflow(
        self,
        requirement_text: str,
        source_file: Optional[str] = None
    ) -> WorkflowResponse:
        """
        启动工作流 - 开始第一次迭代

        Args:
            requirement_text: 需求文档文本
            source_file: 源文件路径

        Returns:
            工作流响应
        """
        analysis_id = f"AN-{uuid.uuid4().hex[:12]}"

        # 初始化迭代记录
        record = IterationRecord(
            record_id=f"IR-{analysis_id}-1",
            analysis_id=analysis_id,
            iteration=1,
            status=IterationStatus.PENDING
        )
        self._iterations[analysis_id] = [record]

        logger.info(f"工作流已启动: {analysis_id}, 文本长度: {len(requirement_text)}")

        # 执行第一次迭代
        return self._execute_iteration(
            analysis_id=analysis_id,
            iteration=1,
            requirement_text=requirement_text,
            source_file=source_file
        )

    def submit_feedback(
        self,
        analysis_id: str,
        feedback: IterationFeedback
    ) -> WorkflowResponse:
        """
        提交用户反馈并触发下一轮迭代

        Args:
            analysis_id: 分析ID
            feedback: 用户反馈

        Returns:
            工作流响应
        """
        if analysis_id not in self._iterations:
            return WorkflowResponse(
                success=False,
                message=f"未找到分析记录: {analysis_id}",
                next_steps=["请先启动工作流"]
            )

        records = self._iterations[analysis_id]
        current_iteration = len(records)

        if current_iteration >= self.MAX_ITERATIONS:
            return WorkflowResponse(
                success=False,
                message=f"已达到最大迭代次数 ({self.MAX_ITERATIONS})",
                analysis_id=analysis_id,
                iteration=current_iteration,
                status=IterationStatus.COMPLETED.value,
                next_steps=["工作流已完成，可查看最终输出"]
            )

        # 更新当前迭代的反馈
        current_record = records[-1]
        current_record.user_feedback = feedback.feedback
        current_record.status = IterationStatus.FEEDBACK_COLLECTED
        current_record.completed_at = datetime.now()

        # 获取上一轮的需求文本和结果
        prev_analysis = current_record.analysis_result
        prev_mindmap = current_record.mind_map_snapshot

        if not prev_analysis:
            return WorkflowResponse(
                success=False,
                message="上一轮分析结果不存在，无法继续迭代",
                next_steps=["请检查工作流状态"]
            )

        logger.info(
            f"迭代反馈已提交: {analysis_id}, 迭代={current_iteration}, "
            f"评分={feedback.rating}, 问题数={len(feedback.specific_issues)}"
        )

        # 执行下一轮迭代
        next_iteration = current_iteration + 1
        return self._execute_iteration(
            analysis_id=analysis_id,
            iteration=next_iteration,
            requirement_text=prev_analysis.document_summary,
            previous_feedback=feedback.feedback,
            previous_analysis=prev_analysis,
            previous_mindmap_data=prev_mindmap
        )

    def _execute_iteration(
        self,
        analysis_id: str,
        iteration: int,
        requirement_text: str,
        source_file: Optional[str] = None,
        previous_feedback: str = "",
        previous_analysis: Optional[DeepAnalysisResult] = None,
        previous_mindmap_data: Optional[dict] = None
    ) -> WorkflowResponse:
        """
        执行单次迭代的完整流程

        流程：需求深度分析 → 思维导图生成 → 测试用例生成
        """
        logger.info(f"执行迭代 {iteration}/3: {analysis_id}")

        # 确保迭代记录存在
        if analysis_id not in self._iterations:
            self._iterations[analysis_id] = []

        records = self._iterations[analysis_id]
        if len(records) < iteration:
            record = IterationRecord(
                record_id=f"IR-{analysis_id}-{iteration}",
                analysis_id=analysis_id,
                iteration=iteration,
                status=IterationStatus.ANALYSIS
            )
            records.append(record)
        else:
            record = records[iteration - 1]
            record.status = IterationStatus.ANALYSIS

        try:
            # Step 1: 深度需求分析
            analysis_input = {
                "text": requirement_text,
                "source": "file" if source_file else "direct_input"
            }
            if source_file:
                analysis_input["file_path"] = source_file

            analysis_result = self._analyzer.run(
                analysis_input,
                iteration=iteration,
                previous_feedback=previous_feedback,
                previous_analysis=previous_analysis
            )

            if not analysis_result.is_success():
                return WorkflowResponse(
                    success=False,
                    message=f"需求分析失败: {analysis_result.error}",
                    analysis_id=analysis_id,
                    iteration=iteration
                )

            analysis_data = analysis_result.data.get("analysis")
            record.analysis_result = analysis_data
            record.status = IterationStatus.ANALYSIS

            # Step 2: 思维导图生成
            previous_mindmap = None
            if previous_mindmap_data:
                try:
                    previous_mindmap = self._mindmap_service.import_from_json(
                        previous_mindmap_data
                    )
                except Exception as e:
                    logger.warning(f"导入上一轮思维导图失败: {e}")

            mind_map = self._mindmap_service.generate_from_analysis(
                analysis_result=analysis_data,
                iteration=iteration,
                previous_mindmap=previous_mindmap,
                user_feedback=previous_feedback
            )
            record.mind_map_snapshot = self._mindmap_service.export_to_json(mind_map)
            record.status = IterationStatus.MINDMAP_GENERATED

            # Step 3: 测试用例生成
            test_cases = self._test_engine.generate_test_cases(
                mind_map=mind_map,
                iteration=iteration,
                feedback=previous_feedback
            )
            record.test_cases = test_cases
            record.status = IterationStatus.TESTCASES_GENERATED

            # 计算质量评分
            record.quality_score = self._calculate_iteration_quality(
                analysis_data, mind_map, test_cases, iteration
            )

            # 记录改进项
            record.improvements = self._identify_improvements(iteration, previous_feedback)

            logger.info(
                f"迭代 {iteration} 完成: 需求={self._count_needs(analysis_data)}, "
                f"节点={mind_map.total_nodes}, 用例={len(test_cases)}, "
                f"质量={record.quality_score.overall}"
            )

            return WorkflowResponse(
                success=True,
                message=f"迭代 {iteration} 完成",
                analysis_id=analysis_id,
                iteration=iteration,
                status=record.status.value,
                data={
                    "analysis": analysis_data.model_dump() if analysis_data else None,
                    "mind_map": self._mindmap_service.export_to_json(mind_map),
                    "test_cases": test_cases,
                    "test_cases_count": len(test_cases),
                    "quality_score": record.quality_score.model_dump(),
                    "improvements": record.improvements,
                    "iteration_summary": {
                        "iteration": iteration,
                        "total_iterations": self.MAX_ITERATIONS,
                        "remaining_iterations": self.MAX_ITERATIONS - iteration
                    }
                },
                next_steps=self._get_next_steps(iteration, record.quality_score.overall)
            )

        except Exception as e:
            logger.opt(exception=True).error(f"迭代 {iteration} 执行失败: {str(e)}")
            record.status = IterationStatus.PENDING
            return WorkflowResponse(
                success=False,
                message=f"迭代执行失败: {str(e)}",
                analysis_id=analysis_id,
                iteration=iteration,
                next_steps=["请重试或联系技术支持"]
            )

    def get_iteration_status(self, analysis_id: str) -> WorkflowResponse:
        """获取迭代状态"""
        if analysis_id not in self._iterations:
            return WorkflowResponse(
                success=False,
                message=f"未找到分析记录: {analysis_id}",
                next_steps=["请先启动工作流"]
            )

        records = self._iterations[analysis_id]
        current = records[-1]

        return WorkflowResponse(
            success=True,
            message=f"当前迭代: {current.iteration}/{self.MAX_ITERATIONS}",
            analysis_id=analysis_id,
            iteration=current.iteration,
            status=current.status.value,
            data={
                "iteration_history": [
                    {
                        "iteration": r.iteration,
                        "status": r.status.value,
                        "quality_score": r.quality_score.overall
                    }
                    for r in records
                ]
            },
            next_steps=self._get_next_steps(current.iteration, current.quality_score.overall)
        )

    def save_mindmap_edits(
        self,
        analysis_id: str,
        edited_nodes: List[Dict[str, Any]]
    ) -> WorkflowResponse:
        """保存用户对思维导图的编辑"""
        if analysis_id not in self._iterations:
            return WorkflowResponse(
                success=False,
                message=f"未找到分析记录: {analysis_id}",
                next_steps=["请先启动工作流"]
            )

        records = self._iterations[analysis_id]
        current = records[-1]

        if not current.mind_map_snapshot:
            return WorkflowResponse(
                success=False,
                message="思维导图尚未生成，无法编辑",
                next_steps=["请等待思维导图生成完成"]
            )

        try:
            mind_map = self._mindmap_service.import_from_json(current.mind_map_snapshot)
            updated_map = self._mindmap_service.apply_user_edits(mind_map, edited_nodes)
            current.mind_map_snapshot = self._mindmap_service.export_to_json(updated_map)
            current.status = IterationStatus.MINDMAP_CONFIRMED

            logger.info(
                f"思维导图编辑已保存: {analysis_id}, "
                f"编辑节点数: {len(edited_nodes)}, 版本: {updated_map.version}"
            )

            return WorkflowResponse(
                success=True,
                message="思维导图编辑已保存",
                analysis_id=analysis_id,
                iteration=current.iteration,
                status=current.status.value,
                data={
                    "mind_map": current.mind_map_snapshot,
                    "version": updated_map.version
                },
                next_steps=[
                    "确认思维导图后，可生成测试用例",
                    "也可以提交反馈进行下一轮迭代优化"
                ]
            )
        except Exception as e:
            logger.opt(exception=True).error(f"保存思维导图编辑失败: {str(e)}")
            return WorkflowResponse(
                success=False,
                message=f"保存失败: {str(e)}",
                next_steps=["请重试"]
            )

    def regenerate_testcases(
        self,
        analysis_id: str,
        selected_methods: Optional[List[str]] = None
    ) -> WorkflowResponse:
        """基于已确认的思维导图重新生成测试用例"""
        if analysis_id not in self._iterations:
            return WorkflowResponse(
                success=False,
                message=f"未找到分析记录: {analysis_id}",
                next_steps=["请先启动工作流"]
            )

        records = self._iterations[analysis_id]
        current = records[-1]

        if not current.mind_map_snapshot:
            return WorkflowResponse(
                success=False,
                message="思维导图尚未生成",
                next_steps=["请先生成思维导图"]
            )

        try:
            mind_map = self._mindmap_service.import_from_json(current.mind_map_snapshot)

            from core.models.deep_analysis import TestMethod
            methods = None
            if selected_methods:
                methods = [TestMethod(m) for m in selected_methods]

            test_cases = self._test_engine.generate_test_cases(
                mind_map=mind_map,
                test_methods=methods,
                iteration=current.iteration,
                previous_cases=current.test_cases
            )
            current.test_cases = test_cases
            current.status = IterationStatus.TESTCASES_GENERATED

            return WorkflowResponse(
                success=True,
                message=f"测试用例已重新生成，共 {len(test_cases)} 条",
                analysis_id=analysis_id,
                iteration=current.iteration,
                status=current.status.value,
                data={
                    "test_cases": test_cases,
                    "test_cases_count": len(test_cases)
                },
                next_steps=[
                    "查看生成的测试用例",
                    "提交反馈进行下一轮迭代优化"
                ]
            )
        except Exception as e:
            logger.opt(exception=True).error(f"重新生成测试用例失败: {str(e)}")
            return WorkflowResponse(
                success=False,
                message=f"生成失败: {str(e)}",
                next_steps=["请重试"]
            )

    def _calculate_iteration_quality(
        self,
        analysis: DeepAnalysisResult,
        mind_map: MindMap,
        test_cases: List[dict],
        iteration: int
    ) -> QualityScore:
        """计算迭代质量评分"""
        if analysis and analysis.quality_score:
            base_score = analysis.quality_score.overall
        else:
            base_score = 0.6

        node_bonus = min(0.1, mind_map.total_nodes * 0.002)
        case_bonus = min(0.1, len(test_cases) * 0.005)
        iteration_bonus = min(0.1, (iteration - 1) * 0.05)

        completeness = min(1.0, base_score + node_bonus)
        accuracy = min(1.0, base_score + iteration_bonus)
        coverage = min(1.0, base_score + case_bonus)
        overall = round((completeness * 0.4 + accuracy * 0.3 + coverage * 0.3), 2)

        return QualityScore(
            completeness=round(completeness, 2),
            accuracy=round(accuracy, 2),
            coverage=round(coverage, 2),
            overall=overall,
            details={
                "iteration": iteration,
                "node_count": mind_map.total_nodes,
                "case_count": len(test_cases)
            }
        )

    def _identify_improvements(
        self, iteration: int, previous_feedback: str
    ) -> List[str]:
        """识别本轮改进项"""
        improvements = []

        if iteration == 1:
            improvements = [
                "完成初始需求分析，识别显性需求和隐性需求",
                "生成初始思维导图，建立测试点框架",
                "应用等价类划分和边界值分析生成首批测试用例"
            ]
        elif iteration == 2:
            improvements = [
                "基于用户反馈补充遗漏的需求点",
                "优化思维导图结构，增加边界条件和异常场景测试点",
                "增加因果图法和场景法测试用例"
            ]
            if previous_feedback:
                improvements.append(f"针对性改进: {previous_feedback[:50]}...")
        elif iteration == 3:
            improvements = [
                "最终精炼，确保需求覆盖率 > 95%",
                "补充非功能性测试用例",
                "应用所有测试方法生成完整测试用例集",
                "质量评分优化，确保综合评分 > 0.85"
            ]

        return improvements

    def _count_needs(self, analysis: DeepAnalysisResult) -> int:
        """统计需求总数"""
        if not analysis:
            return 0
        return (
            len(analysis.explicit_needs) +
            len(analysis.implicit_needs) +
            len(analysis.boundary_conditions) +
            len(analysis.exception_scenarios) +
            len(analysis.non_functional_needs)
        )

    def _get_next_steps(self, iteration: int, quality_score: float) -> List[str]:
        """获取下一步操作建议"""
        if iteration < self.MAX_ITERATIONS:
            return [
                "查看当前分析结果和思维导图",
                "编辑思维导图，调整测试点结构",
                "提交反馈，触发下一轮迭代优化",
                f"还可进行 {self.MAX_ITERATIONS - iteration} 次迭代"
            ]
        else:
            if quality_score >= 0.85:
                return [
                    "三次迭代已完成，质量评分达到优秀",
                    "可导出最终测试用例集",
                    "可导出最终思维导图"
                ]
            else:
                return [
                    "三次迭代已完成",
                    "可手动补充测试用例",
                    "建议基于当前结果进行人工审查"
                ]