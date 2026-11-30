# AI Agent 模块

基于 LangChain 构建的智能测试 Agent 系统。

## Agent 列表

| Agent | 文件 | 功能 |
|-------|------|------|
| BaseAgent | base/base_agent.py | Agent基类 |
| RequirementParser | requirement/requirement_parser_agent.py | 需求解析 |
| TestGenerator | testcase/test_generator_agent.py | 测试用例生成 |
| ComprehensiveTestGenerator | testcase/comprehensive_test_generator.py | 综合测试生成 |
| BugCorrelator | bug/bug_correlator_agent.py | Bug关联分析 |
| ChangeDetector | change/change_detection_agent.py | 变更检测 |
| UITestGenerator | ui/ui_test_generator_agent.py | UI测试生成 |

## 工作流程

```
需求文档 -> RequirementParser -> 结构化需求
    ↓
TestGenerator -> 测试用例
    ↓
BugCorrelator -> Bug关联分析
    ↓
ChangeDetector -> 变更影响分析
```

## 使用示例

```python
from agents.requirement.requirement_parser_agent import RequirementParserAgent

# 创建Agent
agent = RequirementParserAgent()

# 解析需求
result = agent.parse("需求文档内容...")
```

## 编排器

线性编排器 `MainOrchestrator` / `WorkflowState` 已下线，多Agent协作统一由 `orchestrator/graph/` 的 LangGraph 人工审核工作流承担。
