"""
需求解析Agent
使用LLM解析需求文档，提取结构化信息
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
import json
import uuid

from agents.base import BaseAgent, AgentResult
from integrations.llm import get_llm_client, get_prompt_manager
from core.models.requirement import Requirement, FunctionPoint
from core.models.base import InputField, OutputField
from utils.logger import get_logger

logger = get_logger(__name__)


def _as_text_list(values: Any) -> List[str]:
    """把 LLM 输出的「字符串 / 对象」混合列表压平成字符串列表。

    提示词要求 ``[{"text": "..."}]``，而领域模型是 ``List[str]``；
    模型也常直接输出字符串。两种形态都接受，避免因格式差异整条解析失败。
    """
    result: List[str] = []
    for item in values or []:
        if isinstance(item, str):
            if item.strip():
                result.append(item.strip())
        elif isinstance(item, dict):
            text = (
                item.get("text")
                or item.get("name")
                or item.get("description")
                or item.get("rule")
                or item.get("scenario")
            )
            if text:
                result.append(str(text).strip())
    return result


class RequirementParserAgent(BaseAgent):
    """
    需求解析Agent
    
    解析需求文档，提取功能点、业务规则、输入输出字段等结构化信息
    """
    
    def __init__(self):
        super().__init__(
            name="requirement_parser",
            description="解析需求文档，提取结构化信息",
            max_retries=3,
            timeout=120
        )

        self._prompt_manager = get_prompt_manager()

    @property
    def _llm_client(self):
        """按调用时解析客户端：Service 为模块级单例，若在 __init__ 里捕获，会把首个请求用户的模型配置泄漏给后续所有用户"""
        return get_llm_client(task="analysis")
    
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据
        
        Args:
            input_data: 输入数据
        
        Returns:
            验证是否通过
        """
        if isinstance(input_data, dict):
            # 检查必要的字段
            if "text" in input_data and input_data["text"]:
                return True
            if "file_path" in input_data and input_data["file_path"]:
                return True
        
        if isinstance(input_data, str) and input_data.strip():
            return True
        
        logger.error("输入数据无效：需要提供text或file_path字段")
        return False
    
    def pre_process(self, input_data: Any, **kwargs) -> Dict[str, Any]:
        """
        预处理输入数据
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            预处理后的数据
        """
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
        
        # 记录上下文
        if self._context:
            self._context.metadata["source"] = result.get("source", "unknown")
        
        return result
    
    def _load_file_content(self, file_path: str) -> str:
        """
        加载文件内容
        
        Args:
            file_path: 文件路径
        
        Returns:
            文件内容
        """
        from utils import document_parser
        
        try:
            result = document_parser.parse(file_path)
            if result.get("success"):
                return result.get("content", "")
            else:
                raise ValueError(f"文件解析失败: {result.get('error')}")
        except Exception as e:
            logger.error(f"加载文件失败: {str(e)}")
            raise
    
    def execute(self, input_data: Dict[str, Any], **kwargs) -> AgentResult:
        """
        执行需求解析
        
        Args:
            input_data: 输入数据（包含text字段）
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        requirement_text = input_data.get("text", "")
        
        if not requirement_text:
            return AgentResult.failure("需求文本为空")
        
        self._context.add_step("parse_requirement", {
            "text_length": len(requirement_text)
        })
        
        try:
            # Step 1: 需求结构化分析
            analysis_result = self._analyze_requirement(requirement_text)
            self._context.add_step("analysis_complete", {
                "function_points_count": len(analysis_result.get("function_points", []))
            })
            
            # Step 2: 生成需求摘要
            summary = self._generate_summary(requirement_text)
            self._context.add_step("summary_complete", {})
            
            # Step 3: 提取输入字段详情
            input_fields_detail = self._extract_input_fields(requirement_text)
            self._context.add_step("input_fields_extracted", {
                "count": len(input_fields_detail)
            })
            
            # Step 4: 构建Requirement对象
            requirement = self._build_requirement(
                analysis_result=analysis_result,
                summary=summary,
                input_fields_detail=input_fields_detail,
                source=input_data.get("source", "unknown"),
                source_path=input_data.get("file_path")
            )
            
            self._context.add_step("requirement_built", {
                "requirement_id": requirement.req_id
            })
            
            return AgentResult.success(
                data={
                    "requirement": requirement,
                    "raw_analysis": analysis_result,
                    "summary": summary
                },
                metrics={
                    "function_points_count": len(requirement.function_points),
                    "business_rules_count": len(requirement.business_rules),
                    "input_fields_count": len(requirement.input_fields)
                }
            )
        
        except Exception as e:
            logger.opt(exception=True).error(f"需求解析失败: {str(e)}")
            return AgentResult.failure(f"需求解析失败: {str(e)}")
    
    def _analyze_requirement(self, text: str) -> Dict[str, Any]:
        """
        分析需求文本
        
        Args:
            text: 需求文本
        
        Returns:
            解析结果
        """
        # 获取Prompt模板
        template = self._prompt_manager.get("requirement_analysis")
        
        if template:
            # 使用LangChain Chain
            from integrations.llm import get_chain_factory
            factory = get_chain_factory()
            chain = factory.get_or_create_chain("requirement_analysis")
            result = self._llm_client.run_chain(chain, {"requirement_text": text})
            
            # 解析JSON
            return json.loads(result)
        else:
            # 直接调用LLM
            prompt = f"""你是一个专业的需求分析师。请分析以下需求文档，提取关键信息。

需求文档：
{text}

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
            
            result = self._llm_client.generate(prompt)
            return json.loads(result)
    
    def _generate_summary(self, text: str) -> str:
        """
        生成需求摘要
        
        Args:
            text: 需求文本
        
        Returns:
            摘要文本
        """
        template = self._prompt_manager.get("requirement_summary")
        
        if template:
            formatted = template.format(requirement_text=text)
            return self._llm_client.generate(formatted)
        else:
            prompt = f"""你是一个专业的需求分析师。请简洁地总结以下需求的核心功能。

需求文档：
{text}

请输出：
1. 核心功能（不超过3点）
2. 关键输入字段
3. 预期输出结果

简洁回答，每点不超过一句话。"""
            
            return self._llm_client.generate(prompt)
    
    def _extract_input_fields(self, text: str) -> List[InputField]:
        """
        提取输入字段详情
        
        Args:
            text: 需求文本
        
        Returns:
            输入字段列表
        """
        # 简化处理，主要依赖_analyze_requirement的结果
        return []
    
    def _build_requirement(
        self,
        analysis_result: Dict[str, Any],
        summary: str,
        input_fields_detail: List[InputField],
        source: str,
        source_path: Optional[str] = None
    ) -> Requirement:
        """
        构建Requirement对象
        
        Args:
            analysis_result: 分析结果
            summary: 摘要
            input_fields_detail: 输入字段详情
            source: 来源
            source_path: 源文件路径
        
        Returns:
            Requirement对象
        """
        # 提取功能点
        function_points = []
        for fp_data in analysis_result.get("function_points", []):
            if isinstance(fp_data, str):
                # 模型有时直接输出功能点名称列表
                function_points.append(FunctionPoint(name=fp_data, description=""))
                continue
            function_points.append(FunctionPoint(
                name=fp_data.get("name", ""),
                description=fp_data.get("description", ""),
                # LLM 输出多为字符串列表，需转换为模型对象
                input_fields=[
                    f if not isinstance(f, str) else InputField(name=f, field_type="string")
                    for f in fp_data.get("input_fields", [])
                ],
                output_fields=[
                    f if not isinstance(f, str) else OutputField(name=f, field_type="string")
                    for f in fp_data.get("output_fields", [])
                ],
                business_rules=_as_text_list(fp_data.get("business_rules", []))
            ))
        
        # 提取业务规则
        business_rules = _as_text_list(analysis_result.get("business_rules", []))
        
        # 提取输入字段
        input_fields = []
        for field_data in analysis_result.get("input_fields", []):
            if isinstance(field_data, str):
                input_fields.append(InputField(name=field_data, field_type="string"))
                continue
            input_fields.append(InputField(
                name=field_data.get("name", ""),
                field_type=field_data.get("type", "string"),
                constraints=field_data.get("constraints", ""),
                required=field_data.get("required", True)
            ))
        
        # 补充input_fields_detail
        for detail in input_fields_detail:
            if not any(f.name == detail.name for f in input_fields):
                input_fields.append(detail)
        
        # 创建Requirement对象
        requirement = Requirement(
            req_id=f"REQ-{uuid.uuid4().hex[:8].upper()}",
            title=function_points[0].name if function_points else "未命名需求",
            content=function_points[0].description if function_points else "",
            function_points=function_points,
            business_rules=business_rules,
            exception_scenarios=_as_text_list(analysis_result.get("exception_scenarios", [])),
            input_fields=input_fields,
            output_fields=[
                f if not isinstance(f, str) else OutputField(name=f, field_type="string")
                for f in analysis_result.get("output_fields", [])
            ],
            summary=summary,
            source=source,
            source_path=source_path
        )
        
        return requirement


class BatchRequirementParserAgent(BaseAgent):
    """
    批量需求解析Agent
    
    批量解析多个需求文档
    """
    
    def __init__(self):
        super().__init__(
            name="batch_requirement_parser",
            description="批量解析需求文档",
            max_retries=2,
            timeout=300
        )
        self._parser_agent = RequirementParserAgent()
    
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据
        
        Args:
            input_data: 输入数据
        
        Returns:
            验证是否通过
        """
        if isinstance(input_data, list) and len(input_data) > 0:
            return True
        if isinstance(input_data, dict) and "requirements" in input_data:
            return len(input_data["requirements"]) > 0
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        执行批量解析
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        # 解析需求列表
        if isinstance(input_data, dict):
            requirements = input_data.get("requirements", [])
        else:
            requirements = input_data
        
        results = []
        errors = []
        
        for idx, req in enumerate(requirements):
            self._context.add_step(f"parse_requirement_{idx}", {
                "index": idx,
                "source": req.get("source", "unknown")
            })
            
            try:
                result = self._parser_agent.run(req)
                if result.is_success():
                    results.append({
                        "index": idx,
                        "success": True,
                        "data": result.data
                    })
                else:
                    errors.append({
                        "index": idx,
                        "error": result.error
                    })
            except Exception as e:
                errors.append({
                    "index": idx,
                    "error": str(e)
                })
        
        return AgentResult.success(
            data={
                "results": results,
                "errors": errors,
                "total": len(requirements),
                "success_count": len(results),
                "error_count": len(errors)
            },
            metrics={
                "total_count": len(requirements),
                "success_count": len(results),
                "error_count": len(errors)
            }
        )