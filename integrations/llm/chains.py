"""
LLM Chain配置
定义项目中使用的LangChain Chain配置
"""
from typing import Dict, Any, Optional, Callable
from langchain.chains import LLMChain, SequentialChain, TransformChain

from .langchain_client import get_llm_client, get_embedding_client
from .prompts import get_prompt_manager
from utils.logger import get_logger

logger = get_logger(__name__)


class ChainFactory:
    """
    Chain工厂类
    
    统一创建和管理项目中的LLM Chain
    """
    
    def __init__(self):
        self._chains: Dict[str, LLMChain] = {}
        self._llm_client = get_llm_client()
        self._prompt_manager = get_prompt_manager()
    
    def create_requirement_analysis_chain(self) -> LLMChain:
        """
        创建需求分析Chain
        
        Returns:
            LLMChain实例
        """
        template = self._prompt_manager.get("requirement_analysis")
        if not template:
            raise ValueError("找不到requirement_analysis模板")
        
        chain = self._llm_client.create_chain(
            prompt_template=template,
            output_key="requirement_analysis"
        )
        
        self._chains["requirement_analysis"] = chain
        logger.info("创建需求分析Chain成功")
        return chain
    
    def create_testcase_generation_chain(self) -> LLMChain:
        """
        创建测试用例生成Chain
        
        Returns:
            LLMChain实例
        """
        template = self._prompt_manager.get("testcase_generation")
        if not template:
            raise ValueError("找不到testcase_generation模板")
        
        chain = self._llm_client.create_chain(
            prompt_template=template,
            output_key="test_cases"
        )
        
        self._chains["testcase_generation"] = chain
        logger.info("创建测试用例生成Chain成功")
        return chain
    
    def create_bug_analysis_chain(self) -> LLMChain:
        """
        创建BUG分析Chain
        
        Returns:
            LLMChain实例
        """
        template = self._prompt_manager.get("bug_analysis")
        if not template:
            raise ValueError("找不到bug_analysis模板")
        
        chain = self._llm_client.create_chain(
            prompt_template=template,
            output_key="bug_analysis"
        )
        
        self._chains["bug_analysis"] = chain
        logger.info("创建BUG分析Chain成功")
        return chain
    
    def create_change_detection_chain(self) -> LLMChain:
        """
        创建变更检测Chain
        
        Returns:
            LLMChain实例
        """
        template = self._prompt_manager.get("change_detection")
        if not template:
            raise ValueError("找不到change_detection模板")
        
        chain = self._llm_client.create_chain(
            prompt_template=template,
            output_key="change_detection"
        )
        
        self._chains["change_detection"] = chain
        logger.info("创建变更检测Chain成功")
        return chain
    
    def get_chain(self, name: str) -> Optional[LLMChain]:
        """
        获取Chain实例
        
        Args:
            name: Chain名称
        
        Returns:
            LLMChain实例
        """
        return self._chains.get(name)
    
    def get_or_create_chain(self, name: str) -> LLMChain:
        """
        获取或创建Chain
        
        Args:
            name: Chain名称
        
        Returns:
            LLMChain实例
        """
        chain = self.get_chain(name)
        if chain:
            return chain
        
        # 根据名称创建
        if name == "requirement_analysis":
            return self.create_requirement_analysis_chain()
        elif name == "testcase_generation":
            return self.create_testcase_generation_chain()
        elif name == "bug_analysis":
            return self.create_bug_analysis_chain()
        elif name == "change_detection":
            return self.create_change_detection_chain()
        else:
            raise ValueError(f"未知的Chain名称: {name}")


class RequirementTestPipeline:
    """
    需求到测试用例的完整Pipeline
    
    串联需求分析、用例生成等多个Chain
    """
    
    def __init__(self):
        self._llm_client = get_llm_client()
        self._prompt_manager = get_prompt_manager()
        self._chain_factory = ChainFactory()
    
    def run(
        self,
        requirement_text: str,
        include_bug_analysis: bool = True
    ) -> Dict[str, Any]:
        """
        运行完整的Pipeline
        
        Args:
            requirement_text: 需求文本
            include_bug_analysis: 是否包含BUG分析
        
        Returns:
            Pipeline执行结果
        """
        import json
        results = {}
        
        try:
            # Step 1: 需求分析
            logger.info("Step 1: 需求分析")
            analysis_chain = self._chain_factory.get_or_create_chain("requirement_analysis")
            analysis_result = self._llm_client.run_chain(
                analysis_chain,
                {"requirement_text": requirement_text}
            )
            
            try:
                results["requirement_analysis"] = json.loads(analysis_result)
            except json.JSONDecodeError:
                results["requirement_analysis"] = {"raw_output": analysis_result}
            
            # Step 2: 测试用例生成
            logger.info("Step 2: 测试用例生成")
            testcase_chain = self._chain_factory.get_or_create_chain("testcase_generation")
            
            # 准备输入
            analysis = results.get("requirement_analysis", {})
            function_desc = json.dumps(analysis.get("function_points", []), ensure_ascii=False)
            input_fields = json.dumps(analysis.get("input_fields", []), ensure_ascii=False)
            test_methods = "等价类划分、边界值分析、场景测试"
            
            testcase_result = self._llm_client.run_chain(
                testcase_chain,
                {
                    "function_description": function_desc,
                    "input_fields": input_fields,
                    "test_methods": test_methods
                }
            )
            
            try:
                results["test_cases"] = json.loads(testcase_result)
            except json.JSONDecodeError:
                results["test_cases"] = {"raw_output": testcase_result}
            
            # Step 3: BUG分析（可选）
            if include_bug_analysis:
                logger.info("Step 3: BUG关联分析")
                analysis_text = results.get("requirement_analysis", {})
                exception_scenarios = analysis_text.get("exception_scenarios", [])
                
                if exception_scenarios:
                    # 生成异常场景测试用例
                    results["exception_test_cases"] = self._generate_exception_cases(
                        exception_scenarios
                    )
            
            results["success"] = True
            logger.info("Pipeline执行完成")
            
        except Exception as e:
            logger.error(f"Pipeline执行失败: {str(e)}", exc_info=True)
            results["success"] = False
            results["error"] = str(e)
        
        return results
    
    def _generate_exception_cases(
        self,
        exception_scenarios: list
    ) -> Dict[str, Any]:
        """生成异常场景测试用例"""
        try:
            prompt = self._prompt_manager.get_template(
                "scenario_test_generation",
                business_flow="异常场景测试",
                alternative_flows=json.dumps(exception_scenarios, ensure_ascii=False)
            )
            
            result = self._llm_client.generate(prompt)
            
            import json
            return json.loads(result)
        except Exception as e:
            logger.warning(f"异常用例生成失败: {str(e)}")
            return {"error": str(e)}


# 全局Chain工厂实例
_chain_factory: Optional[ChainFactory] = None


def get_chain_factory() -> ChainFactory:
    """
    获取全局Chain工厂实例
    
    Returns:
        ChainFactory实例
    """
    global _chain_factory
    if _chain_factory is None:
        _chain_factory = ChainFactory()
    return _chain_factory


def get_requirement_test_pipeline() -> RequirementTestPipeline:
    """
    获取需求测试Pipeline
    
    Returns:
        RequirementTestPipeline实例
    """
    return RequirementTestPipeline()