"""
示例Agent
演示如何使用BaseAgent创建自定义Agent
"""
from typing import Any, Dict
from agents.base import BaseAgent, AgentResult


class ExampleAgent(BaseAgent):
    """
    示例Agent
    
    演示如何继承BaseAgent并实现抽象方法
    """
    
    def __init__(self):
        super().__init__(
            name="example_agent",
            description="示例Agent，演示基本用法",
            max_retries=3,
            timeout=60
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据
        
        Args:
            input_data: 输入数据
        
        Returns:
            验证是否通过
        """
        # 示例：验证输入是否为字典且包含必要字段
        if not isinstance(input_data, dict):
            self.logger.error("输入数据必须是字典类型")
            return False
        
        if "text" not in input_data:
            self.logger.error("输入数据必须包含'text'字段")
            return False
        
        return True
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        执行Agent的核心逻辑
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        try:
            # 获取输入文本
            text = input_data.get("text", "")
            
            # 记录步骤
            self._context.add_step("process_text", {"text_length": len(text)})
            
            # 处理文本（示例：转换为大写）
            processed_text = text.upper()
            
            # 记录处理结果
            self._context.add_step("result", {"processed_length": len(processed_text)})
            
            # 返回成功结果
            return AgentResult.success(
                data={
                    "original_text": text,
                    "processed_text": processed_text,
                    "length": len(processed_text)
                }
            )
        
        except Exception as e:
            self.logger.opt(exception=True).error(f"处理失败: {str(e)}")
            return AgentResult.failure(error=str(e))
    
    def pre_process(self, input_data: Any, **kwargs) -> Any:
        """
        预处理输入数据
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            预处理后的数据
        """
        # 示例：去除文本首尾空格
        if isinstance(input_data, dict) and "text" in input_data:
            input_data["text"] = input_data["text"].strip()
        
        return input_data
    
    def post_process(self, result: AgentResult, **kwargs) -> AgentResult:
        """
        后处理执行结果
        
        Args:
            result: 执行结果
            **kwargs: 额外参数
        
        Returns:
            后处理后的结果
        """
        # 示例：添加额外信息
        if result.is_success() and result.data:
            result.data["agent_name"] = self.name
            result.data["processed_at"] = self._context.start_time.isoformat()
        
        return result


# 使用示例
if __name__ == "__main__":
    # 创建Agent实例
    agent = ExampleAgent()
    
    # 准备输入数据
    input_data = {
        "text": "  hello world  "
    }
    
    # 运行Agent
    result = agent.run(input_data)
    
    # 输出结果
    print(f"状态: {result.status.value}")
    print(f"数据: {result.data}")
    print(f"指标: {result.metrics}")
    
    # 获取上下文
    context = agent.get_context()
    print(f"执行时间: {context.execution_time}秒")
    print(f"步骤数: {len(context.steps)}")