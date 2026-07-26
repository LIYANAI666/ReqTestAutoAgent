"""
变更检测Agent
用于检测需求变更并自动标记需要更新的测试用例

核心功能：
1. 检测需求内容变更（通过文本相似度比较）
2. 识别受影响的测试用例
3. 自动标记需要更新的测试用例
4. 生成变更影响分析报告
"""
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
from enum import Enum

from agents.base.base_agent import BaseAgent, AgentResult
from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.base import RequirementChange, Priority
from integrations.vector_store import get_vector_store_manager
from utils.logger import get_logger

logger = get_logger(__name__)


class ChangeType(str, Enum):
    """变更类型枚举"""
    ADD = "新增"
    MODIFY = "修改"
    DELETE = "删除"
    RENAME = "重命名"


class ChangeImpact(str, Enum):
    """变更影响级别枚举"""
    HIGH = "高"      # 严重影响，需要立即更新用例
    MEDIUM = "中"    # 中等影响，建议更新用例
    LOW = "低"       # 低影响，可选择性更新
    NONE = "无"      # 无影响


class ChangeDetectionResult(BaseAgent):
    """变更检测结果模型"""
    
    def __init__(
        self,
        requirement_id: str,
        changes: List[RequirementChange],
        affected_test_cases: List[str],
        impact_analysis: Dict[str, Any]
    ):
        self.requirement_id = requirement_id
        self.changes = changes
        self.affected_test_cases = affected_test_cases
        self.impact_analysis = impact_analysis
        self.detection_time = datetime.now()
    
    def to_dict(self):
        return {
            "requirement_id": self.requirement_id,
            "changes": [c.dict() for c in self.changes],
            "affected_test_cases": self.affected_test_cases,
            "impact_analysis": self.impact_analysis,
            "detection_time": self.detection_time.isoformat()
        }


class ChangeDetectionAgent(BaseAgent):
    """
    变更检测Agent
    
    负责检测需求变更并标记受影响的测试用例
    """
    
    def __init__(self, name: str = "change_detection_agent", description: str = ""):
        super().__init__(
            name=name,
            description=description or "检测需求变更并自动标记需要更新的测试用例",
            max_retries=3,
            timeout=120
        )
        self.vector_store = get_vector_store_manager()
        self.similarity_threshold = 0.8  # 相似度阈值，低于此值认为发生变更
    
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据
        
        Args:
            input_data: 输入数据，包含以下字段：
                - requirement: 当前需求对象
                - previous_requirement: 历史需求对象（可选）
                - project_id: 项目ID
        
        Returns:
            验证是否通过
        """
        if not isinstance(input_data, dict):
            self.logger.error("输入数据必须是字典类型")
            return False
        
        if "requirement" not in input_data:
            self.logger.error("输入数据缺少requirement字段")
            return False
        
        if not isinstance(input_data["requirement"], Requirement):
            self.logger.error("requirement必须是Requirement对象")
            return False
        
        return True
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        执行变更检测
        
        Args:
            input_data: 输入数据，包含：
                - requirement: 当前需求对象
                - previous_requirement: 历史需求对象（可选）
                - project_id: 项目ID（可选）
            
            kwargs:
                - test_cases: 相关测试用例列表（可选）
        
        Returns:
            Agent执行结果，包含变更检测结果
        """
        try:
            requirement = input_data["requirement"]
            previous_requirement = input_data.get("previous_requirement")
            project_id = input_data.get("project_id")
            test_cases = kwargs.get("test_cases", [])
            
            # 1. 检测变更
            changes = self._detect_changes(requirement, previous_requirement)
            
            if not changes:
                self.logger.info(f"需求 {requirement.req_id} 未检测到变更")
                return AgentResult.success(
                    data={
                        "requirement_id": requirement.req_id,
                        "changes": [],
                        "affected_test_cases": [],
                        "impact_analysis": {"overall_impact": "无"}
                    },
                    metrics={"change_count": 0, "affected_cases_count": 0}
                )
            
            # 2. 分析影响范围
            affected_test_cases, impact_analysis = self._analyze_impact(
                requirement,
                changes,
                test_cases,
                project_id
            )
            
            # 3. 标记需要更新的测试用例
            self._mark_test_cases_for_update(affected_test_cases, changes)
            
            # 4. 更新需求状态为已变更
            requirement.status = "changed"
            
            result = {
                "requirement_id": requirement.req_id,
                "changes": [c.dict() for c in changes],
                "affected_test_cases": affected_test_cases,
                "impact_analysis": impact_analysis
            }
            
            self.logger.info(
                f"变更检测完成: 需求 {requirement.req_id}, "
                f"检测到 {len(changes)} 处变更, "
                f"影响 {len(affected_test_cases)} 个测试用例"
            )
            
            return AgentResult.success(
                data=result,
                metrics={
                    "change_count": len(changes),
                    "affected_cases_count": len(affected_test_cases),
                    "overall_impact": impact_analysis.get("overall_impact", "未知")
                }
            )
        
        except Exception as e:
            self.logger.error(f"变更检测失败: {str(e)}", exc_info=True)
            return AgentResult.failure(str(e))
    
    def _detect_changes(
        self,
        current: Requirement,
        previous: Optional[Requirement]
    ) -> List[RequirementChange]:
        """
        检测需求变更
        
        Args:
            current: 当前需求
            previous: 历史需求
        
        Returns:
            变更记录列表
        """
        changes = []
        
        if not previous:
            return changes
        
        # 比较各个字段
        fields_to_compare = [
            ("title", "标题"),
            ("description", "描述"),
            ("content", "内容"),
            ("priority", "优先级"),
            ("module", "模块"),
            ("version", "版本")
        ]
        
        for field_name, display_name in fields_to_compare:
            current_value = getattr(current, field_name, None)
            previous_value = getattr(previous, field_name, None)
            
            if current_value != previous_value:
                changes.append(RequirementChange(
                    change_type="修改",
                    field_name=display_name,
                    old_value=str(previous_value),
                    new_value=str(current_value),
                    changed_at=datetime.now(),
                    reason=f"{display_name}发生变更"
                ))
        
        # 比较功能点
        current_func_points = {fp.name for fp in current.function_points}
        previous_func_points = {fp.name for fp in previous.function_points} if previous else set()
        
        # 新增的功能点
        for fp_name in current_func_points - previous_func_points:
            changes.append(RequirementChange(
                change_type="新增",
                field_name="功能点",
                old_value=None,
                new_value=fp_name,
                changed_at=datetime.now(),
                reason=f"新增功能点: {fp_name}"
            ))
        
        # 删除的功能点
        for fp_name in previous_func_points - current_func_points:
            changes.append(RequirementChange(
                change_type="删除",
                field_name="功能点",
                old_value=fp_name,
                new_value=None,
                changed_at=datetime.now(),
                reason=f"删除功能点: {fp_name}"
            ))
        
        # 比较业务规则
        current_rules = set(current.business_rules)
        previous_rules = set(previous.business_rules) if previous else set()
        
        for rule in current_rules - previous_rules:
            changes.append(RequirementChange(
                change_type="新增",
                field_name="业务规则",
                old_value=None,
                new_value=rule,
                changed_at=datetime.now(),
                reason=f"新增业务规则"
            ))
        
        for rule in previous_rules - current_rules:
            changes.append(RequirementChange(
                change_type="删除",
                field_name="业务规则",
                old_value=rule,
                new_value=None,
                changed_at=datetime.now(),
                reason=f"删除业务规则"
            ))
        
        return changes
    
    def _analyze_impact(
        self,
        requirement: Requirement,
        changes: List[RequirementChange],
        test_cases: List[TestCase],
        project_id: Optional[str]
    ) -> Tuple[List[str], Dict[str, Any]]:
        """
        分析变更影响
        
        Args:
            requirement: 需求对象
            changes: 变更列表
            test_cases: 测试用例列表
            project_id: 项目ID
        
        Returns:
            受影响的测试用例ID列表和影响分析结果
        """
        affected_test_cases = []
        impact_analysis = {
            "overall_impact": ChangeImpact.NONE.value,
            "high_impact_cases": [],
            "medium_impact_cases": [],
            "low_impact_cases": [],
            "change_details": []
        }
        
        # 根据变更类型判断影响级别
        high_impact_fields = ["内容", "功能点", "业务规则"]
        medium_impact_fields = ["标题", "描述"]
        low_impact_fields = ["优先级", "模块", "版本"]
        
        for change in changes:
            field_name = change.field_name
            impact_level = ChangeImpact.LOW
            
            if field_name in high_impact_fields:
                impact_level = ChangeImpact.HIGH
            elif field_name in medium_impact_fields:
                impact_level = ChangeImpact.MEDIUM
            
            impact_analysis["change_details"].append({
                "field": field_name,
                "change_type": change.change_type,
                "impact_level": impact_level.value,
                "old_value": change.old_value,
                "new_value": change.new_value
            })
        
        # 确定整体影响级别
        if any(c["impact_level"] == ChangeImpact.HIGH.value for c in impact_analysis["change_details"]):
            impact_analysis["overall_impact"] = ChangeImpact.HIGH.value
        elif any(c["impact_level"] == ChangeImpact.MEDIUM.value for c in impact_analysis["change_details"]):
            impact_analysis["overall_impact"] = ChangeImpact.MEDIUM.value
        elif any(c["impact_level"] == ChangeImpact.LOW.value for c in impact_analysis["change_details"]):
            impact_analysis["overall_impact"] = ChangeImpact.LOW.value
        
        # 找出受影响的测试用例
        for test_case in test_cases:
            if test_case.requirement_id == requirement.req_id:
                # 根据需求的影响级别决定测试用例的影响级别
                if impact_analysis["overall_impact"] == ChangeImpact.HIGH.value:
                    impact_analysis["high_impact_cases"].append(test_case.test_id)
                elif impact_analysis["overall_impact"] == ChangeImpact.MEDIUM.value:
                    impact_analysis["medium_impact_cases"].append(test_case.test_id)
                else:
                    impact_analysis["low_impact_cases"].append(test_case.test_id)
                
                affected_test_cases.append(test_case.test_id)
        
        # 如果没有提供测试用例列表，从向量库中搜索相关用例
        if not test_cases and project_id:
            try:
                # 使用向量相似度搜索相关测试用例
                query_text = f"{requirement.title} {requirement.description or ''}"
                results = self.vector_store.search(
                    collection_name="testcases",
                    query=query_text,
                    top_k=20,
                    filters={"project_id": project_id}
                )
                
                for result in results:
                    test_id = result.get("test_id")
                    if test_id and test_id not in affected_test_cases:
                        affected_test_cases.append(test_id)
            except Exception as e:
                self.logger.warning(f"从向量库搜索测试用例失败: {str(e)}")
        
        return affected_test_cases, impact_analysis
    
    def _mark_test_cases_for_update(
        self,
        test_case_ids: List[str],
        changes: List[RequirementChange]
    ) -> None:
        """
        标记需要更新的测试用例
        
        Args:
            test_case_ids: 测试用例ID列表
            changes: 变更列表
        
        Returns:
            None
        """
        from data import get_database, TestCaseModel
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 构建更新原因
            change_descriptions = []
            for change in changes:
                if change.change_type == "新增":
                    change_descriptions.append(f"新增{change.field_name}")
                elif change.change_type == "删除":
                    change_descriptions.append(f"删除{change.field_name}")
                elif change.change_type == "修改":
                    change_descriptions.append(f"修改{change.field_name}")
            
            update_reason = "; ".join(change_descriptions)[:500]
            
            # 更新测试用例
            session.query(TestCaseModel).filter(
                TestCaseModel.test_id.in_(test_case_ids)
            ).update({
                "needs_update": True,
                "update_reason": update_reason,
                "updated_at": datetime.now()
            })
            
            session.commit()
            self.logger.info(f"已标记 {len(test_case_ids)} 个测试用例需要更新")
        
        except Exception as e:
            session.rollback()
            self.logger.error(f"标记测试用例需要更新失败: {str(e)}")
        finally:
            session.close()
    
    def compare_with_version(
        self,
        requirement: Requirement,
        version: str
    ) -> AgentResult:
        """
        与指定版本比较
        
        Args:
            requirement: 当前需求
            version: 历史版本号
        
        Returns:
            变更检测结果
        """
        from data import get_database, RequirementModel
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 查询历史版本
            previous_req = session.query(RequirementModel).filter(
                RequirementModel.requirement_id == requirement.req_id,
                RequirementModel.version == version
            ).first()
            
            if not previous_req:
                return AgentResult.failure(f"未找到版本 {version}")
            
            # 转换为领域模型
            from services import get_requirement_service
            req_service = get_requirement_service()
            previous_requirement = req_service._convert_to_domain(previous_req)
            
            # 执行变更检测
            return self.execute({
                "requirement": requirement,
                "previous_requirement": previous_requirement
            })
        
        finally:
            session.close()
    
    def detect_all_changes(self, project_id: str = None) -> AgentResult:
        """
        批量检测项目中所有需求的变更
        
        Args:
            project_id: 项目ID（可选）
        
        Returns:
            所有需求的变更检测结果
        """
        from data import get_database, RequirementModel
        
        db = get_database()
        session = db.get_session()
        
        try:
            query = session.query(RequirementModel)
            if project_id:
                query = query.filter(RequirementModel.project_id == project_id)
            
            requirements = query.all()
            all_results = []
            
            for req_model in requirements:
                # 获取最新版本和历史版本
                latest_version = session.query(RequirementModel).filter(
                    RequirementModel.requirement_id == req_model.requirement_id
                ).order_by(RequirementModel.version.desc()).first()
                
                previous_version = session.query(RequirementModel).filter(
                    RequirementModel.requirement_id == req_model.requirement_id
                ).order_by(RequirementModel.version.desc()).offset(1).first()
                
                if latest_version and previous_version:
                    from services import get_requirement_service
                    req_service = get_requirement_service()
                    
                    current = req_service._convert_to_domain(latest_version)
                    previous = req_service._convert_to_domain(previous_version)
                    
                    result = self.execute({
                        "requirement": current,
                        "previous_requirement": previous,
                        "project_id": project_id
                    })
                    
                    if result.data and result.data.get("changes"):
                        all_results.append(result.data)
            
            return AgentResult.success(
                data={"changes": all_results},
                metrics={"total_requirements_checked": len(requirements), "requirements_with_changes": len(all_results)}
            )
        
        finally:
            session.close()