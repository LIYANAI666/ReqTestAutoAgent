"""
需求解析服务
提供需求解析的业务逻辑
"""
from typing import Any, Dict, List, Optional
from datetime import datetime

from agents.requirement.requirement_parser_agent import (
    RequirementParserAgent,
    BatchRequirementParserAgent
)
from core.models.requirement import Requirement
from integrations.llm import get_embedding_client
from utils.logger import get_logger

logger = get_logger(__name__)


class RequirementService:
    """
    需求解析服务
    
    封装需求解析的业务逻辑
    """
    
    def __init__(self):
        self._parser_agent = RequirementParserAgent()
        self._batch_parser_agent = BatchRequirementParserAgent()
        self._embedding_client = get_embedding_client()
    
    def parse_requirement(
        self,
        text: Optional[str] = None,
        file_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        解析单个需求
        
        Args:
            text: 需求文本
            file_path: 需求文件路径
        
        Returns:
            解析结果字典
        """
        # 准备输入数据
        if text:
            input_data = text
        elif file_path:
            input_data = {"file_path": file_path}
        else:
            raise ValueError("必须提供text或file_path")
        
        # 调用Agent解析
        result = self._parser_agent.run(input_data)
        
        if result.is_success():
            requirement = result.data.get("requirement")
            
            # 生成向量表示
            if requirement:
                requirement.vector_content = self._generate_vector(requirement)
            
            return {
                "success": True,
                "requirement": requirement,
                "raw_analysis": result.data.get("raw_analysis"),
                "summary": result.data.get("summary"),
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def parse_requirements_batch(
        self,
        requirements: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        批量解析需求
        
        Args:
            requirements: 需求列表
        
        Returns:
            批量解析结果
        """
        result = self._batch_parser_agent.run(requirements)
        
        if result.is_success():
            # 为成功的结果生成向量
            for item in result.data.get("results", []):
                requirement = item.get("data", {}).get("requirement")
                if requirement:
                    requirement.vector_content = self._generate_vector(requirement)
            
            return {
                "success": True,
                "results": result.data.get("results", []),
                "errors": result.data.get("errors", []),
                "total": result.data.get("total", 0),
                "success_count": result.data.get("success_count", 0),
                "error_count": result.data.get("error_count", 0),
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def _generate_vector(self, requirement: Requirement) -> List[float]:
        """
        生成需求向量表示
        
        Args:
            requirement: Requirement对象
        
        Returns:
            向量
        """
        try:
            # 组合需求的关键信息生成向量
            text_parts = [
                requirement.title or "",
                requirement.content or "",
                requirement.summary or ""
            ]
            
            # 添加功能点
            for fp in requirement.function_points:
                text_parts.append(fp.name or "")
                text_parts.append(fp.description or "")
            
            # 添加业务规则
            for rule in requirement.business_rules:
                text_parts.append(rule.description or "")
            
            combined_text = " ".join(filter(None, text_parts))
            
            if combined_text:
                return self._embedding_client.embed_text(combined_text)
            else:
                return []
        
        except Exception as e:
            logger.warning(f"生成向量失败: {str(e)}")
            return []
    
    def compare_requirements(
        self,
        req1: Requirement,
        req2: Requirement
    ) -> Dict[str, Any]:
        """
        比较两个需求的差异
        
        Args:
            req1: 需求1
            req2: 需求2
        
        Returns:
            差异分析结果
        """
        from integrations.llm import get_llm_client, get_prompt_manager
        
        prompt_manager = get_prompt_manager()
        llm_client = get_llm_client()
        
        template = prompt_manager.get("change_detection")
        
        if template:
            formatted = template.format(
                original_requirement=req1.content,
                new_requirement=req2.content
            )
            result = llm_client.generate(formatted)
            
            import json
            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return {"raw_result": result}
        else:
            return {"error": "模板不存在"}
    
    def _convert_to_domain(self, model) -> Requirement:
        """
        将数据库模型转换为领域模型
        
        Args:
            model: 数据库模型
        
        Returns:
            Requirement领域模型
        """
        from core.models.requirement import FunctionPoint, BusinessRule, InputField, OutputField
        from core.models.base import Priority, RequirementStatus
        
        # 解析功能点
        function_points = []
        if hasattr(model, 'function_points') and model.function_points:
            for fp_data in model.function_points:
                if isinstance(fp_data, dict):
                    function_points.append(FunctionPoint(
                        name=fp_data.get('name', ''),
                        description=fp_data.get('description', ''),
                        input_fields=[
                            InputField(**f) if isinstance(f, dict) else f
                            for f in fp_data.get('input_fields', [])
                        ],
                        output_fields=[
                            OutputField(**f) if isinstance(f, dict) else f
                            for f in fp_data.get('output_fields', [])
                        ],
                        business_rules=fp_data.get('business_rules', [])
                    ))
                else:
                    function_points.append(fp_data)
        
        # 解析业务规则
        business_rules = []
        if hasattr(model, 'business_rules') and model.business_rules:
            for rule in model.business_rules:
                if isinstance(rule, dict):
                    business_rules.append(BusinessRule(description=rule.get('description', '')))
                elif isinstance(rule, str):
                    business_rules.append(BusinessRule(description=rule))
                else:
                    business_rules.append(rule)
        
        # 解析输入字段
        input_fields = []
        if hasattr(model, 'input_fields') and model.input_fields:
            for field in model.input_fields:
                if isinstance(field, dict):
                    input_fields.append(InputField(**field))
                else:
                    input_fields.append(field)
        
        # 解析输出字段
        output_fields = []
        if hasattr(model, 'output_fields') and model.output_fields:
            for field in model.output_fields:
                if isinstance(field, dict):
                    output_fields.append(OutputField(**field))
                elif isinstance(field, str):
                    output_fields.append(OutputField(name=field, field_type='string'))
                else:
                    output_fields.append(field)
        
        # 创建Requirement对象
        return Requirement(
            req_id=model.requirement_id,  # 数据库中存储的是requirement_id字段
            title=model.title or '',
            description=model.description or '',
            content=model.content or '',
            project_id=model.project_id,
            module=model.module,
            version=model.version or 'v1.0',
            priority=Priority(model.priority) if model.priority else Priority.P2,
            status=RequirementStatus(model.status) if model.status else RequirementStatus.NEW,
            function_points=function_points,
            business_rules=business_rules,
            exception_scenarios=model.exception_scenarios or [],
            input_fields=input_fields,
            output_fields=output_fields,
            summary=getattr(model, 'summary', None),
            source=getattr(model, 'source', None)
        )


# 全局服务实例
_requirement_service: Optional[RequirementService] = None


def get_requirement_service() -> RequirementService:
    """
    获取全局需求服务实例
    
    Returns:
        RequirementService实例
    """
    global _requirement_service
    if _requirement_service is None:
        _requirement_service = RequirementService()
    return _requirement_service