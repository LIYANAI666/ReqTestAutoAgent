"""
BUG服务
提供BUG关联和分析的业务逻辑
"""
from typing import Any, Dict, List, Optional, Type
from datetime import datetime

from agents.bug.bug_correlator_agent import BugCorrelatorAgent, BugAnalyzerAgent
from core.models.requirement import Requirement
from core.models.bug import Bug
from core.models.base import BugSeverity
from core.models.testcase import TestCase
from integrations.llm import get_embedding_client
from utils.logger import get_logger

logger = get_logger(__name__)


class BugService:
    """
    BUG服务
    
    封装BUG关联和分析的业务逻辑
    """
    
    def __init__(self):
        self._correlator_agent = BugCorrelatorAgent()
        self._analyzer_agent = BugAnalyzerAgent()
        self._embedding_client = get_embedding_client()
    
    def correlate_bugs(
        self,
        requirement: Requirement,
        historical_bugs: Optional[List[Bug]] = None
    ) -> Dict[str, Any]:
        """
        关联BUG
        
        Args:
            requirement: 需求对象
            historical_bugs: 历史BUG列表
        
        Returns:
            关联结果
        """
        # 如果没有提供历史BUG，使用空的列表
        if historical_bugs is None:
            historical_bugs = []
        
        result = self._correlator_agent.run(
            requirement,
            historical_bugs=historical_bugs
        )
        
        if result.is_success():
            # 为异常用例生成向量
            exception_cases = result.data.get("exception_test_cases", [])
            for case in exception_cases:
                case.vector_content = self._generate_vector(case)
            
            return {
                "success": True,
                "requirement_id": requirement.requirement_id,
                "similar_bugs": result.data.get("similar_bugs", []),
                "bug_analysis": result.data.get("bug_analysis", {}),
                "exception_test_cases": exception_cases,
                "risk_assessment": result.data.get("risk_assessment", {}),
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def analyze_bug(self, bug: Bug) -> Dict[str, Any]:
        """
        分析BUG
        
        Args:
            bug: BUG对象
        
        Returns:
            分析结果
        """
        result = self._analyzer_agent.run(bug)
        
        if result.is_success():
            return {
                "success": True,
                "bug": result.data.get("bug"),
                "analysis": result.data.get("analysis", {}),
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def batch_correlate(
        self,
        requirements: List[Requirement],
        historical_bugs: Optional[List[Bug]] = None
    ) -> Dict[str, Any]:
        """
        批量关联BUG
        
        Args:
            requirements: 需求列表
            historical_bugs: 历史BUG列表
        
        Returns:
            批量关联结果
        """
        results = []
        errors = []
        
        for req in requirements:
            try:
                result = self.correlate_bugs(req, historical_bugs)
                if result.get("success"):
                    results.append(result)
                else:
                    errors.append({
                        "requirement_id": req.requirement_id,
                        "error": result.get("error")
                    })
            except Exception as e:
                errors.append({
                    "requirement_id": req.requirement_id,
                    "error": str(e)
                })
        
        # 合并异常用例
        all_exception_cases = []
        for result in results:
            all_exception_cases.extend(result.get("exception_test_cases", []))
        
        return {
            "success": True,
            "results": results,
            "errors": errors,
            "total_requirements": len(requirements),
            "success_count": len(results),
            "error_count": len(errors),
            "total_exception_cases": len(all_exception_cases)
        }
    
    def get_bugs_by_module(
        self,
        bugs: List[Bug],
        module: str
    ) -> List[Bug]:
        """
        按模块筛选BUG
        
        Args:
            bugs: BUG列表
            module: 模块名称
        
        Returns:
            筛选后的BUG列表
        """
        return [bug for bug in bugs if bug.module == module]
    
    def get_bugs_by_severity(
        self,
        bugs: List[Bug],
        severity: BugSeverity
    ) -> List[Bug]:
        """
        按严重程度筛选BUG
        
        Args:
            bugs: BUG列表
            severity: 严重程度
        
        Returns:
            筛选后的BUG列表
        """
        return [bug for bug in bugs if bug.severity == severity]
    
    def get_bugs_by_type(
        self,
        bugs: List[Bug],
        bug_type: str
    ) -> List[Bug]:
        """
        按类型筛选BUG
        
        Args:
            bugs: BUG列表
            bug_type: BUG类型
        
        Returns:
            筛选后的BUG列表
        """
        return [bug for bug in bugs if bug.bug_type == bug_type]
    
    def generate_bug_statistics(self, bugs: List[Bug]) -> Dict[str, Any]:
        """
        生成BUG统计
        
        Args:
            bugs: BUG列表
        
        Returns:
            统计数据
        """
        if not bugs:
            return {
                "total_count": 0,
                "by_severity": {},
                "by_type": {},
                "by_module": {},
                "open_count": 0,
                "closed_count": 0
            }
        
        # 按严重程度统计
        by_severity = {}
        for bug in bugs:
            severity = bug.severity.value if bug.severity else "未知"
            by_severity[severity] = by_severity.get(severity, 0) + 1
        
        # 按类型统计
        by_type = {}
        for bug in bugs:
            bug_type = bug.bug_type if bug.bug_type else "未知"
            by_type[bug_type] = by_type.get(bug_type, 0) + 1
        
        # 按模块统计
        by_module = {}
        for bug in bugs:
            module = bug.module or "未分类"
            by_module[module] = by_module.get(module, 0) + 1
        
        # 按状态统计
        open_count = sum(1 for bug in bugs if bug.status == "open")
        closed_count = sum(1 for bug in bugs if bug.status == "closed")
        
        return {
            "total_count": len(bugs),
            "by_severity": by_severity,
            "by_type": by_type,
            "by_module": by_module,
            "open_count": open_count,
            "closed_count": closed_count
        }
    
    def _generate_vector(self, test_case: TestCase) -> List[float]:
        """
        生成测试用例向量
        
        Args:
            test_case: 测试用例
        
        Returns:
            向量
        """
        try:
            text_parts = [
                test_case.title or "",
                test_case.module or "",
                test_case.exception_scenario or ""
            ]
            
            combined_text = " ".join(filter(None, text_parts))
            
            if combined_text:
                return self._embedding_client.embed_text(combined_text)
            else:
                return []
        
        except Exception as e:
            logger.warning(f"生成向量失败: {str(e)}")
            return []


# 全局服务实例
_bug_service: Optional[BugService] = None


def get_bug_service() -> BugService:
    """
    获取全局BUG服务实例
    
    Returns:
        BugService实例
    """
    global _bug_service
    if _bug_service is None:
        _bug_service = BugService()
    return _bug_service