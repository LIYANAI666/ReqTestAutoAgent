"""
Agent抽象基类
定义所有Agent的通用接口和行为
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List
from datetime import datetime
from enum import Enum
import time
import traceback

from tenacity import retry, stop_after_attempt, wait_exponential

from utils.logger import get_logger
from config.settings import settings


class AgentStatus(str, Enum):
    """Agent状态枚举"""
    IDLE = "idle"              # 空闲
    RUNNING = "running"        # 运行中
    SUCCESS = "success"        # 成功
    FAILED = "failed"          # 失败
    TIMEOUT = "timeout"        # 超时


class AgentResult:
    """
    Agent执行结果类
    
    封装Agent的执行结果，包含状态、数据、错误信息等
    """
    
    def __init__(
        self,
        status: AgentStatus = AgentStatus.IDLE,
        data: Any = None,
        error: Optional[str] = None,
        metrics: Optional[Dict[str, Any]] = None
    ):
        self.status = status
        self.data = data
        self.error = error
        self.metrics = metrics or {}
        self.timestamp = datetime.now()
    
    def is_success(self) -> bool:
        """判断是否执行成功"""
        return self.status == AgentStatus.SUCCESS
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "status": self.status.value,
            "data": self.data,
            "error": self.error,
            "metrics": self.metrics,
            "timestamp": self.timestamp.isoformat()
        }
    
    @classmethod
    def success(cls, data: Any = None, metrics: Optional[Dict] = None) -> "AgentResult":
        """创建成功结果"""
        return cls(
            status=AgentStatus.SUCCESS,
            data=data,
            metrics=metrics
        )
    
    @classmethod
    def failure(cls, error: str, metrics: Optional[Dict] = None) -> "AgentResult":
        """创建失败结果"""
        return cls(
            status=AgentStatus.FAILED,
            error=error,
            metrics=metrics
        )


class AgentContext:
    """
    Agent上下文类
    
    管理Agent执行过程中的上下文信息
    """
    
    def __init__(
        self,
        agent_name: str,
        input_data: Any = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.agent_name = agent_name
        self.input_data = input_data
        self.metadata = metadata or {}
        self.start_time = datetime.now()
        self.end_time: Optional[datetime] = None
        self.execution_time: Optional[float] = None
        self.steps: List[Dict[str, Any]] = []
    
    def add_step(self, step_name: str, data: Any = None) -> None:
        """添加执行步骤"""
        self.steps.append({
            "step_name": step_name,
            "data": data,
            "timestamp": datetime.now().isoformat()
        })
    
    def complete(self) -> None:
        """标记上下文完成"""
        self.end_time = datetime.now()
        self.execution_time = (self.end_time - self.start_time).total_seconds()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "agent_name": self.agent_name,
            "metadata": self.metadata,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "execution_time": self.execution_time,
            "steps": self.steps
        }


class BaseAgent(ABC):
    """
    Agent抽象基类
    
    所有Agent必须继承此类并实现抽象方法
    提供统一的执行框架、错误处理、日志记录和性能监控
    """
    
    def __init__(
        self,
        name: str,
        description: str = "",
        max_retries: int = 3,
        timeout: int = 300
    ):
        """
        初始化Agent
        
        Args:
            name: Agent名称
            description: Agent描述
            max_retries: 最大重试次数
            timeout: 超时时间（秒）
        """
        self.name = name
        self.description = description
        self.max_retries = max_retries
        self.timeout = timeout
        self.logger = get_logger(f"agent.{name}")
        self.status = AgentStatus.IDLE
        self._context: Optional[AgentContext] = None
    
    @abstractmethod
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        执行Agent的核心逻辑（抽象方法）
        
        子类必须实现此方法
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        pass
    
    @abstractmethod
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据（抽象方法）
        
        子类必须实现此方法
        
        Args:
            input_data: 输入数据
        
        Returns:
            验证是否通过
        """
        pass
    
    def pre_process(self, input_data: Any, **kwargs) -> Any:
        """
        预处理输入数据
        
        子类可以重写此方法进行数据预处理
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            预处理后的数据
        """
        return input_data
    
    def post_process(self, result: AgentResult, **kwargs) -> AgentResult:
        """
        后处理执行结果
        
        子类可以重写此方法进行结果后处理
        
        Args:
            result: 执行结果
            **kwargs: 额外参数
        
        Returns:
            后处理后的结果
        """
        return result
    
    def run(self, input_data: Any, **kwargs) -> AgentResult:
        """
        运行Agent（主入口）
        
        包含完整的执行流程：验证 -> 预处理 -> 执行 -> 后处理
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        # 初始化上下文
        self._context = AgentContext(
            agent_name=self.name,
            input_data=input_data,
            metadata=kwargs
        )
        
        start_time = time.time()
        self.status = AgentStatus.RUNNING
        
        try:
            # 记录开始
            self.logger.info(f"Agent [{self.name}] 开始执行")
            self._context.add_step("start", {"input_type": type(input_data).__name__})
            
            # 验证输入
            if not self.validate_input(input_data):
                error_msg = f"输入数据验证失败"
                self.logger.error(error_msg)
                return AgentResult.failure(error_msg)
            
            self._context.add_step("validate", {"status": "passed"})
            
            # 预处理
            processed_data = self.pre_process(input_data, **kwargs)
            self._context.add_step("pre_process", {"status": "completed"})
            
            # 执行核心逻辑（带重试）
            result = self._execute_with_retry(processed_data, **kwargs)
            
            # 后处理
            result = self.post_process(result, **kwargs)
            self._context.add_step("post_process", {"status": "completed"})
            
            # 计算执行时间
            execution_time = time.time() - start_time
            
            # 更新指标
            if result.metrics is None:
                result.metrics = {}
            result.metrics.update({
                "execution_time": execution_time,
                "agent_name": self.name,
                "steps_count": len(self._context.steps)
            })
            
            # 标记完成
            self._context.complete()
            self.status = AgentStatus.SUCCESS
            
            self.logger.info(
                f"Agent [{self.name}] 执行完成, "
                f"状态: {result.status.value}, "
                f"耗时: {execution_time:.2f}秒"
            )
            
            return result
        
        except Exception as e:
            self.status = AgentStatus.FAILED
            error_msg = f"Agent [{self.name}] 执行失败: {str(e)}"
            self.logger.opt(exception=True).error(error_msg)
            
            # 记录异常信息
            if self._context:
                self._context.add_step("error", {
                    "error": str(e),
                    "traceback": traceback.format_exc()
                })
                self._context.complete()
            
            return AgentResult.failure(
                error=error_msg,
                metrics={
                    "execution_time": time.time() - start_time,
                    "agent_name": self.name
                }
            )
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def _execute_with_retry(self, input_data: Any, **kwargs) -> AgentResult:
        """
        带重试机制的执行
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        try:
            return self.execute(input_data, **kwargs)
        except Exception as e:
            self.logger.warning(f"Agent [{self.name}] 执行失败，准备重试: {str(e)}")
            raise
    
    def get_context(self) -> Optional[AgentContext]:
        """
        获取当前执行上下文
        
        Returns:
            Agent上下文
        """
        return self._context
    
    def get_status(self) -> AgentStatus:
        """
        获取Agent状态
        
        Returns:
            Agent状态
        """
        return self.status
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        获取性能指标
        
        Returns:
            性能指标字典
        """
        if self._context:
            return {
                "agent_name": self.name,
                "status": self.status.value,
                "execution_time": self._context.execution_time,
                "steps_count": len(self._context.steps),
                "steps": self._context.steps
            }
        return {
            "agent_name": self.name,
            "status": self.status.value
        }
    
    def __repr__(self) -> str:
        """字符串表示"""
        return f"<{self.__class__.__name__}(name='{self.name}', status='{self.status.value}')>"
    
    def __str__(self) -> str:
        """字符串表示"""
        return f"Agent[{self.name}] - {self.description}"


class AsyncBaseAgent(BaseAgent):
    """
    异步Agent基类
    
    支持异步执行的Agent
    """
    
    @abstractmethod
    async def execute_async(self, input_data: Any, **kwargs) -> AgentResult:
        """
        异步执行Agent的核心逻辑（抽象方法）
        
        子类必须实现此方法
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        pass
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        同步执行（调用异步方法）
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        import asyncio
        return asyncio.run(self.execute_async(input_data, **kwargs))
    
    async def run_async(self, input_data: Any, **kwargs) -> AgentResult:
        """
        异步运行Agent
        
        Args:
            input_data: 输入数据
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        # 简化版本，完整实现需要处理异步上下文
        return self.run(input_data, **kwargs)