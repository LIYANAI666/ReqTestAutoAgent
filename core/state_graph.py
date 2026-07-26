"""
Agent状态图（StateGraph模式）
为Agent编排提供标准化的状态流转和节点管理能力
"""
from typing import Any, Callable, Dict, Generic, List, Optional, Set, TypeVar
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from utils.logger import get_logger

logger = get_logger(__name__)

StateT = TypeVar('StateT', bound=BaseModel)


class NodeStatus(str, Enum):
    """节点执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ConditionalEdge(BaseModel):
    """条件边：根据状态决定下一个节点"""
    condition: Callable[[Any], str]
    routes: Dict[str, str] = Field(default_factory=dict)
    default: str = ""

    model_config = ConfigDict(arbitrary_types_allowed=True)


class NodeResult(BaseModel):
    """节点执行结果"""
    node_name: str
    status: NodeStatus
    output: Optional[Any] = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class StateGraphNode(BaseModel):
    """状态图节点"""
    name: str
    handler: Callable[[Any], Any]
    retry_count: int = 0
    max_retries: int = 3
    timeout: Optional[int] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)


class StateGraph(Generic[StateT]):
    """
    Agent状态图
    
    实现节点→边→条件路由的标准化Agent编排模式。
    适配Python 3.8环境，不依赖langgraph。
    
    Usage:
        graph = StateGraph[MyState](initial_state)
        graph.add_node("parse", parse_handler)
        graph.add_node("generate", generate_handler)
        graph.add_edge("parse", "generate")
        graph.add_conditional_edge("generate", lambda s: "done" if s.is_complete else "retry", {
            "done": "__end__",
            "retry": "generate"
        })
        result = graph.run()
    """
    
    def __init__(self, initial_state: StateT):
        self._initial_state = initial_state
        self._nodes: Dict[str, StateGraphNode] = {}
        self._edges: Dict[str, str] = {}  # from → to
        self._conditional_edges: Dict[str, ConditionalEdge] = {}
        self._entry_point: Optional[str] = None
        self._results: List[NodeResult] = []
        self._state: StateT = initial_state
    
    def add_node(
        self,
        name: str,
        handler: Callable[[StateT], StateT],
        max_retries: int = 3,
        timeout: Optional[int] = None
    ) -> 'StateGraph[StateT]':
        """添加节点"""
        self._nodes[name] = StateGraphNode(
            name=name,
            handler=handler,
            max_retries=max_retries,
            timeout=timeout
        )
        if self._entry_point is None:
            self._entry_point = name
        return self
    
    def add_edge(self, from_node: str, to_node: str) -> 'StateGraph[StateT]':
        """添加边"""
        self._edges[from_node] = to_node
        return self
    
    def add_conditional_edge(
        self,
        from_node: str,
        condition: Callable[[StateT], str],
        routes: Dict[str, str],
        default: str = ""
    ) -> 'StateGraph[StateT]':
        """添加条件边"""
        self._conditional_edges[from_node] = ConditionalEdge(
            condition=condition,
            routes=routes,
            default=default
        )
        return self
    
    def set_entry_point(self, node_name: str) -> 'StateGraph[StateT]':
        """设置入口节点"""
        self._entry_point = node_name
        return self
    
    def run(self) -> StateT:
        """执行状态图"""
        if not self._entry_point:
            raise ValueError("No entry point set")
        
        current_node = self._entry_point
        visited: Set[str] = set()
        max_iterations = len(self._nodes) * 10  # 防止无限循环
        
        while current_node != "__end__" and len(visited) < max_iterations:
            if current_node in visited and current_node not in self._conditional_edges:
                logger.warning(f"Node {current_node} already visited, breaking cycle")
                break
            
            if current_node not in self._nodes:
                logger.error(f"Node {current_node} not found in graph")
                break
            
            visited.add(current_node)
            node = self._nodes[current_node]
            
            # 执行节点
            start_time = datetime.now()
            result = NodeResult(node_name=current_node, status=NodeStatus.RUNNING)
            
            try:
                for attempt in range(node.max_retries + 1):
                    try:
                        self._state = node.handler(self._state)
                        result.status = NodeStatus.COMPLETED
                        result.output = self._state
                        break
                    except Exception as e:
                        if attempt < node.max_retries:
                            logger.warning(
                                f"Node {current_node} attempt {attempt + 1} failed: {e}, retrying..."
                            )
                            node.retry_count = attempt + 1
                        else:
                            raise
            except Exception as e:
                result.status = NodeStatus.FAILED
                result.error = str(e)
                logger.error(f"Node {current_node} failed after {node.max_retries + 1} attempts: {e}")
            
            result.duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            self._results.append(result)
            
            if result.status == NodeStatus.FAILED:
                break
            
            # 确定下一个节点
            next_node = self._determine_next(current_node)
            current_node = next_node
        
        return self._state
    
    def _determine_next(self, current_node: str) -> str:
        """确定下一个节点"""
        # 条件边优先
        if current_node in self._conditional_edges:
            ce = self._conditional_edges[current_node]
            route = ce.condition(self._state)
            next_node = ce.routes.get(route, ce.default)
            if next_node:
                logger.debug(f"Conditional edge: {current_node} → {route} → {next_node}")
                return next_node
        
        # 普通边
        if current_node in self._edges:
            return self._edges[current_node]
        
        return "__end__"
    
    def get_results(self) -> List[NodeResult]:
        """获取执行结果"""
        return self._results
    
    def get_summary(self) -> Dict[str, Any]:
        """获取执行摘要"""
        completed = sum(1 for r in self._results if r.status == NodeStatus.COMPLETED)
        failed = sum(1 for r in self._results if r.status == NodeStatus.FAILED)
        total_duration = sum(r.duration_ms for r in self._results)
        
        return {
            "total_nodes": len(self._nodes),
            "executed": len(self._results),
            "completed": completed,
            "failed": failed,
            "total_duration_ms": total_duration,
            "nodes": [
                {
                    "name": r.node_name,
                    "status": r.status.value,
                    "duration_ms": r.duration_ms,
                    "error": r.error
                }
                for r in self._results
            ]
        }