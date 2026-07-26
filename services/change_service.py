"""
变更检测服务
提供需求变更检测和测试用例标记功能
"""
from typing import Any, Dict, List, Optional
from datetime import datetime

from core.models.requirement import Requirement
from core.models.testcase import TestCase
from agents.change.change_detection_agent import ChangeDetectionAgent
from data import get_database, RequirementModel, TestCaseModel
from utils.logger import get_logger

logger = get_logger(__name__)


class ChangeDetectionService:
    """
    变更检测服务
    
    提供以下功能：
    1. 检测单个需求变更
    2. 批量检测项目需求变更
    3. 标记受影响的测试用例
    4. 生成变更影响报告
    """
    
    def __init__(self):
        self.agent = ChangeDetectionAgent()
    
    def detect_requirement_change(
        self,
        requirement_id: str,
        new_content: Optional[str] = None,
        new_version: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        检测需求变更
        
        Args:
            requirement_id: 需求ID
            new_content: 新的需求内容（可选）
            new_version: 新版本号（可选）
        
        Returns:
            变更检测结果
        """
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取当前需求
            req_model = session.query(RequirementModel).filter(
                RequirementModel.requirement_id == requirement_id
            ).order_by(RequirementModel.version.desc()).first()
            
            if not req_model:
                return {"success": False, "error": "需求不存在"}
            
            # 获取上一个版本
            previous_model = session.query(RequirementModel).filter(
                RequirementModel.requirement_id == requirement_id
            ).order_by(RequirementModel.version.desc()).offset(1).first()
            
            # 转换为领域模型
            current_req = self._convert_to_domain(req_model)
            
            # 如果提供了新内容，创建一个临时的变更后需求
            if new_content:
                current_req.content = new_content
                current_req.version = new_version or f"v{int(req_model.version[1:]) + 1}" if req_model.version.startswith("v") else "v2"
            
            previous_req = self._convert_to_domain(previous_model) if previous_model else None
            
            # 获取相关测试用例
            test_cases = session.query(TestCaseModel).filter(
                TestCaseModel.requirement_id == requirement_id
            ).all()
            domain_test_cases = [self._convert_testcase_to_domain(tc) for tc in test_cases]
            
            # 执行变更检测
            result = self.agent.execute({
                "requirement": current_req,
                "previous_requirement": previous_req,
                "project_id": req_model.project_id
            }, test_cases=domain_test_cases)
            
            if result.is_success():
                return {
                    "success": True,
                    **result.data,
                    "metrics": result.metrics
                }
            else:
                return {"success": False, "error": result.error}
        
        except Exception as e:
            logger.error(f"检测需求变更失败: {str(e)}")
            return {"success": False, "error": str(e)}
        finally:
            session.close()
    
    def batch_detect_changes(self, project_id: str = None) -> Dict[str, Any]:
        """
        批量检测项目中所有需求的变更
        
        Args:
            project_id: 项目ID（可选）
        
        Returns:
            批量变更检测结果
        """
        try:
            result = self.agent.detect_all_changes(project_id)
            
            if result.is_success():
                return {
                    "success": True,
                    **result.data,
                    "metrics": result.metrics
                }
            else:
                return {"success": False, "error": result.error}
        
        except Exception as e:
            logger.error(f"批量检测变更失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def get_affected_test_cases(self, requirement_id: str) -> List[Dict[str, Any]]:
        """
        获取受需求变更影响的测试用例列表
        
        Args:
            requirement_id: 需求ID
        
        Returns:
            受影响的测试用例列表
        """
        db = get_database()
        session = db.get_session()
        
        try:
            test_cases = session.query(TestCaseModel).filter(
                TestCaseModel.requirement_id == requirement_id,
                TestCaseModel.needs_update == True
            ).all()
            
            return [self._convert_testcase_to_dict(tc) for tc in test_cases]
        
        finally:
            session.close()
    
    def update_test_cases_status(self, test_case_ids: List[str], needs_update: bool = False) -> Dict[str, Any]:
        """
        更新测试用例状态
        
        Args:
            test_case_ids: 测试用例ID列表
            needs_update: 是否需要更新
        
        Returns:
            更新结果
        """
        db = get_database()
        session = db.get_session()
        
        try:
            count = session.query(TestCaseModel).filter(
                TestCaseModel.test_id.in_(test_case_ids)
            ).update({
                "needs_update": needs_update,
                "updated_at": datetime.now()
            })
            
            session.commit()
            
            return {
                "success": True,
                "updated_count": count
            }
        
        except Exception as e:
            session.rollback()
            logger.error(f"更新测试用例状态失败: {str(e)}")
            return {"success": False, "error": str(e)}
        finally:
            session.close()
    
    def generate_change_report(self, requirement_id: str) -> Dict[str, Any]:
        """
        生成变更影响报告
        
        Args:
            requirement_id: 需求ID
        
        Returns:
            变更影响报告
        """
        # 先检测变更
        detection_result = self.detect_requirement_change(requirement_id)
        
        if not detection_result["success"]:
            return detection_result
        
        changes = detection_result.get("changes", [])
        affected_cases = detection_result.get("affected_test_cases", [])
        impact_analysis = detection_result.get("impact_analysis", {})
        
        # 获取需求详情
        db = get_database()
        session = db.get_session()
        
        try:
            req_model = session.query(RequirementModel).filter(
                RequirementModel.requirement_id == requirement_id
            ).first()
            
            if not req_model:
                return {"success": False, "error": "需求不存在"}
            
            # 获取受影响测试用例的详细信息
            affected_cases_details = []
            if affected_cases:
                cases = session.query(TestCaseModel).filter(
                    TestCaseModel.test_id.in_(affected_cases)
                ).all()
                
                for case in cases:
                    affected_cases_details.append({
                        "test_id": case.test_id,
                        "title": case.title,
                        "priority": case.priority,
                        "status": case.status,
                        "needs_update": case.needs_update,
                        "update_reason": case.update_reason
                    })
            
            report = {
                "requirement_id": requirement_id,
                "requirement_title": req_model.title,
                "project_id": req_model.project_id,
                "module": req_model.module,
                "report_generated_at": datetime.now().isoformat(),
                "overall_impact": impact_analysis.get("overall_impact", "无"),
                "change_summary": {
                    "total_changes": len(changes),
                    "affected_test_cases_count": len(affected_cases),
                    "high_impact_count": len(impact_analysis.get("high_impact_cases", [])),
                    "medium_impact_count": len(impact_analysis.get("medium_impact_cases", [])),
                    "low_impact_count": len(impact_analysis.get("low_impact_cases", []))
                },
                "changes": changes,
                "impact_details": impact_analysis.get("change_details", []),
                "affected_test_cases": affected_cases_details
            }
            
            return {"success": True, "report": report}
        
        finally:
            session.close()
    
    def _convert_to_domain(self, model: RequirementModel) -> Requirement:
        """将数据库模型转换为领域模型"""
        from services import get_requirement_service
        
        service = get_requirement_service()
        return service._convert_to_domain(model)
    
    def _convert_testcase_to_domain(self, model: TestCaseModel) -> TestCase:
        """将测试用例数据库模型转换为领域模型"""
        from services import get_testcase_service
        
        service = get_testcase_service()
        return service._convert_to_domain(model)
    
    def _convert_testcase_to_dict(self, model: TestCaseModel) -> Dict[str, Any]:
        """将测试用例转换为字典"""
        return {
            "id": model.id,
            "test_id": model.test_id,
            "title": model.title,
            "description": model.description,
            "requirement_id": model.requirement_id,
            "project_id": model.project_id,
            "module": model.module,
            "priority": model.priority,
            "status": model.status,
            "test_method": model.test_method,
            "needs_update": model.needs_update,
            "update_reason": model.update_reason,
            "created_at": model.created_at.isoformat() if model.created_at else None,
            "updated_at": model.updated_at.isoformat() if model.updated_at else None
        }


# 单例服务
_change_detection_service = None


def get_change_detection_service() -> ChangeDetectionService:
    """获取变更检测服务实例"""
    global _change_detection_service
    if _change_detection_service is None:
        _change_detection_service = ChangeDetectionService()
    return _change_detection_service