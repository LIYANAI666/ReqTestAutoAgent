# 阶段 C：AI Agent / LangGraph / LLM 集成审计（只读）

> 审计时间：2026-11-23
> 范围：orchestrator/graph、orchestrator/main_orchestrator、agents/*、integrations/llm、config/prompts.yaml。
> 结论均附 file:line；未调用真实付费模型。

---

## 1. 目标工作流节点逐项核对

目标链（11 节点） vs 实际 LangGraph（10 节点，`orchestrator/graph/graph.py#L72-L93`）：

| # | 目标节点 | 实际实现 | 结论 |
|---|---|---|---|
| 1 | parse_sources | `nodes.py#L47-L85`，调 `WorkflowService.ingest_file/ingest_text` | DONE |
| 2 | analyze_requirements | `nodes.py#L88-L119`，**不调用 LLM**，仅把上一步 test_points 转成 facts（`needs_confirmation=True`） | PARTIAL |
| 3 | generate_test_points | `nodes.py#L122-L142` → `WorkflowService.build_mindmap(analysis_id, user_id)`（LLM/视觉） | DONE |
| 4 | human_review_interrupt | `nodes.py#L145-L171`，`interrupt(payload)` + SQLite checkpointer | DONE |
| 5 | normalize_mindmap | `nodes.py#L226-L269` + `persist_confirmed_version#L174-L223`，写 `mindmap_versions(is_confirmed=True)`、回写当前版本、旧用例置 `needs_review` | DONE |
| 6 | **analyze_function_hierarchy** | **图中不存在**（graph.py 无该节点，nodes.py 无对应函数） | NOT_IMPLEMENTED |
| 7 | plan_test_coverage | `nodes.py#L272-L286` → `test_planning_service.build_test_plan`（纯规则） | DONE |
| 8 | generate_cases_by_subfunction | `nodes.py#L393-L445`，按 (主功能, 子功能) 分批调 LLM | DONE（模型注入有缺陷，见 §4） |
| 9 | validate_cases | `nodes.py#L448-L463` → `validate_cases`（6 项校验） | DONE |
| 10 | repair_missing_cases | `nodes.py#L466-L499`，仅补 missing 点，最多 1 轮（图条件 `_after_validate`） | DONE |
| 11 | persist_results | `nodes.py#L502-L532` + `_save_cases#L535-L565` 写 `WorkflowTestCaseEntity` | DONE（编号/去重有缺陷，见 §5） |

### 工作流机制

- State：`WorkflowGraphState(TypedDict, total=False)`，全部可序列化（`state.py#L9-L57`）。
- Checkpoint：独立 SQLite `data/graph_checkpoints.db`，`thread_id = task_id`（`service.py#L22-L39`、`L120-L121`）。
- 人工审核：`interrupt()` 挂起 + `Command(resume=payload)` 恢复，不重跑上游（`service.py#L90-L107`）。
- 取消：`update_state({"status": "cancelled"})`，不删除 checkpoint（`service.py#L109-L115`）。
- 失败/重试：节点内 try/except 写 `errors`；生成阶段按批 continue；无节点级自动重试。
- 持久化：mindmap 版本、用例真实落库；analysis 状态不回写。

---

## 2. 当前到底有几套工作流

| 工作流 | 入口 | 实现 | 被谁调用 |
|---|---|---|---|
| A. 线性工作流 | `/api/v1/workflow/*`（13 接口） | `services/workflow_service.py` 直接调 LLM，**不经过 agents** | 前端 AnalysisView/MindMapView/TestCasesView 等 |
| B. LangGraph 人工审核 | `/api/v1/workflow/graph/*`（4 接口） | `orchestrator/graph/*`，10 节点 + checkpointer | 前端 MindMapReview |
| C. 旧主编排器 | `/api/v1/workflows/*`（8 接口） | `orchestrator/main_orchestrator.py` 串行调多个 Agent | 前端无调用；`/testcases/generate` 使用 |
| D. 自研 StateGraph | 无 API | `core/state_graph.py`，docstring 明确「不依赖 langgraph」 | 仅 `tests/unit/test_state_graph.py` |
| E. 深度分析迭代 | `/api/v1/deep-analysis/*` | `services/iteration_service.py` + `deep_analyzer_agent` | 前端无调用 |

结论：生产可用入口是 A 与 B；C/E 为旁路；D 为死代码（仅单测）。

---

## 3. Agent 层清单

| Agent | 模型创建 | Prompt 来源 | JSON 处理 | 重试/超时 | 实际调用方 |
|---|---|---|---|---|---|
| BaseAgent | — | — | — | tenacity 3 次重试（`base_agent.py#L316-L331`） | 所有子类 |
| requirement_parser_agent | `get_llm_client()` 无 user_id（`L26-L35`） | PromptManager `requirement_analysis` | `json.loads` 直解（`L192-L203`） | 继承 BaseAgent | requirement_service、comprehensive 路由 |
| deep_analyzer_agent | 全局 LLM | PromptManager | 结构化解析 | 继承 | iteration_service（deep-analysis） |
| test_generator_agent | `get_llm_client()` 无 user_id（`#L36`） | PromptManager | `json.loads`（`#L217`、`#L424`） | 继承 | testcase_service（旧链路） |
| comprehensive_test_generator | 各自 `__init__` | 硬编码/PromptManager | 部分 JSON | 继承 | main_orchestrator（C/D 链路） |
| ui_test_generator_agent | 继承但不走 `run()` | 无 PromptManager | 规则生成 + 可选 LLM | **绕过 BaseAgent.run，无 tenacity 重试**（`#L339-L347` 重写 execute，返回 dict） | ui_test 路由 |
| bug_correlator_agent | 全局 LLM | PromptManager | `json.loads`（`#L185/L320/L638`） | 继承 | bug_service（无前端调用） |
| change_detection_agent | 全局 LLM | PromptManager | `json.loads` | 继承 | change_service（无前端调用），并反向 import services |

关键结论：

1. **所有 Agent 都无法使用用户模型配置**：`BaseAgent.__init__` 无 `user_id` 参数（`base_agent.py#L134-L156`），子类统一 `get_llm_client()`。只有 `WorkflowService` 走 `_llm_for(user_id)`。
2. **输出无 Pydantic 校验**：多处以 `json.loads` 直接解析 LLM 文本（证据见上表），失败即抛异常依赖重试。
3. **Prompt 全部硬编码在 `integrations/llm/prompts.py`**；`config/prompts.yaml` 在全仓库**无任何引用**（已 grep 验证），属死配置。
4. `ChainFactory` 模板缺失时抛 `ValueError`，不会静默回退（`chains.py#L15-L45`）。

---

## 4. LLM 集成与模型注入

| 能力 | 实现 | 结论 |
|---|---|---|
| 统一客户端 | `LLMClient` 惰性创建 ChatOpenAI，temperature/max_tokens/timeout/base_url 来自 settings（`langchain_client.py#L25-L83`） | DONE |
| 用户模型配置 | `get_llm_client(user_id)` → `resolve_user_llm_settings`，按 `config_id:updated_at` 缓存（`L424-L465`） | DONE |
| 线性工作流注入 | `WorkflowService._llm_for(user_id)` 用于 4 处 LLM/视觉调用（`workflow_service.py#L171/L288/L309/L665`） | DONE |
| LangGraph 用例生成注入 | `generate_cases_via_llm` 调 `get_llm_client()` **未传 user_id**（`nodes.py#L341`） | PARTIAL |
| Agent 注入 | 无 user_id（见 §3） | NOT_CONNECTED |
| 视觉模型 | `settings.LLM_VISION_MODEL`（默认 qwen-vl-plus）+ `analyze_images`（`L85-L127`） | DONE |
| 连接测试 | `LLMProviderService._probe` 真实请求 `/chat/completions`（`llm_provider_service.py#L268-L299`） | DONE（SSRF 风险见阶段 B） |
| Demo 模式 | 未发现开关 | NOT_IMPLEMENTED |
| Ollama | PROVIDER_PRESETS 标记 `status: planned`（`L55-L61`），无专用适配 | PARTIAL |

模型注入链路现状：

```
用户配置 → llm_provider_configs(加密) → llm_config_resolver → get_llm_client(user_id)
   ├─ WorkflowService（线性工作流）        ✅ 已注入
   ├─ LangGraph 用例生成                   ❌ 未传 user_id
   └─ 全部 Agent（8 个）                   ❌ 无 user_id 入口
```

---

## 5. 已知实现缺陷（阶段 C 新增）

| 级别 | 问题 | 证据 |
|---|---|---|
| P1 | 目标节点 `analyze_function_hierarchy` 完全缺失 | `graph.py#L72-L81` |
| P1 | `analyze_requirements` 不调 LLM，需求事实由测试点反推 | `nodes.py#L88-L119` |
| P1 | LangGraph 生成用例不按用户模型配置 | `nodes.py#L341` |
| P1 | Agent 层无 user 维度，用户模型配置对 Agent 无效 | `base_agent.py#L134-L156` |
| P2 | JSON 解析失败静默返回 `[]`，整批丢弃且不重试 | `nodes.py#L319-L336` |
| P2 | `_save_cases` 以 `count(existing)` 递增 `case_no`，重复生成会产生编号冲突/重复用例 | `nodes.py#L535-L547` |
| P2 | 落库不过滤 `invalid` 用例，校验结果只做展示 | `nodes.py#L448-L532` |
| P2 | `normalize_mindmap` 校验失败且非 edit 时仅告警继续 | `nodes.py#L244-L246` |
| P2 | UI Agent 重写 `execute` 签名并返回 dict，绕过统一步骤/重试/度量 | `ui_test_generator_agent.py#L339-L347` |
| P2 | `config/prompts.yaml` 为死配置，Prompt 实际硬编码 | `integrations/llm/prompts.py` 全文 |
| P3 | `needs_user_input` 分支直接 END，恢复后再次 confirm 行为未验证 | `graph.py#L42-L45`、`service.py#L90-L107` |

---

## 6. 测试证据（尚未执行）

已存在但本轮未运行：
- `tests/integration/test_graph_workflow.py`（LangGraph 集成）
- `tests/unit/test_test_planning.py`、`test_graph_state.py`
- `tests/api/test_workflow_graph.py`、`test_workflow_cases.py`

阶段 E 将实际执行并记录通过/失败/跳过数量。

---

## 7. 阶段 C 结论

1. **LangGraph 工作流骨架真实存在且可运行**：10 个节点、TypedDict State、SQLite checkpointer、interrupt/resume、定向补生成、用例落库均有代码证据；与目标链相比**缺 1 个节点（analyze_function_hierarchy）**，且 `analyze_requirements` 是轻量转换而非 AI 分析。
2. **「动态用例规划」是确定性规则实现**（方法选择 + 基准数量 + 优先级加权），不是 LLM 随意估算，可审计性较好；但方法选择基于关键词正则，覆盖不了复杂语义。
3. **模型配置注入只覆盖线性工作流**，LangGraph 生成与全部 Agent 仍用全局模型——这是「用户模型管理」与「实际生成链路」之间最大的断点。
4. **Prompt 管理名不副实**：`config/prompts.yaml` 未使用，Prompt 分散硬编码。
5. 生成结果质量依赖 LLM 输出，JSON 失败仅静默丢批，缺少结构化输出校验与自动修复（除 1 轮补点）。
