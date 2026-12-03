# REFACTOR_GAP_ANALYSIS.md — V2 目标差距分析（2026-11-23）

> 前置：[CODEBASE_AUDIT.md](file:///e:/学习课件/ReqTestAutoAgent/docs/CODEBASE_AUDIT.md)、[ARCHITECTURE_AND_CALL_CHAIN.md](file:///e:/学习课件/ReqTestAutoAgent/docs/ARCHITECTURE_AND_CALL_CHAIN.md)
> 本文只做差距分析，不含代码修改；所有「缺失/部分」判定均有阶段 A–F 的源码证据。
> 历史文档中 P1–P5 的完成声明已逐项复核：LangGraph、simple-mind-map、规划器、Alembic 基线属实；「模型注入完成」「用例追溯闭环」被高估。

---

## 1. V2 重点能力 × 当前真实状态

| # | V2 重点 | 历史声明 | 本次核实 | 证据 |
|---|---|---|---|---|
| 1 | LangGraph 工作流 | ✅ 完成 | **基本属实**：10 节点、checkpointer、interrupt/resume | `orchestrator/graph/graph.py#L72-L93` |
| 2 | Vision LLM 处理原型图 | ✅ | **属实但未联调**：`analyze_images` + `_llm_for(user_id)` | `langchain_client.py#L85-L127` |
| 3 | simple-mind-map 集成 | ✅ | **属实**，旧 el-tree 组件仍保留 | `components/mind-map/*` |
| 4 | 脑图结构化模型 | ✅ | **部分**：有版本表/确认位，但前端保存未提供渲染快照 | `mindmap_poc.py`、`MindMapView.vue#L322` |
| 5 | 测试点 ↔ 用例追溯 | ✅ | **仅新表具备**；页面维护的旧表无追溯字段 | `workflow_entity.py` vs `testcase_entity.py` |
| 6 | 动态用例数量规划 | ✅ | **属实**，确定性规则引擎（非 LLM 估算） | `test_planning_service.py#L85-L127` |
| 7 | 分批生成 + 质量校验 | ✅ | **属实**，按主/子功能分批，6 项校验，1 轮补生成 | `orchestrator/graph/nodes.py#L393-L499` |

---

## 2. 核心业务缺口（按影响排序）

### 2.1 用例双库（P0）
- **状态**：✅ 已于 2026-11-23 实施（方案 B）：`test_cases` 补齐 V2 字段，生成直写用例库，历史 `workflow_test_cases` 数据已由迁移搬迁，前端复制逻辑删除。
- 生成写入 `workflow_test_cases`，页面维护 `test_cases`；两表无外键、无映射、无同步。
- 前端以 `batchCreateLibrary` 做一次性复制，`test_point_id / mindmap_version_id / generation_task_id / source_refs` 在复制中丢失。
- LangGraph 结果无日常入口（仅隐藏页 `/workflow-cases`）。
- 证据：`api/routes/testcases.py`、`services/workflow_service.py#L629-L816`、`TestCasesView.vue#L610/L641`。

### 2.2 用户模型配置未覆盖生成链路（P1）
- 线性工作流注入成功；LangGraph 生成 `get_llm_client()` 未传 user_id；8 个 Agent 无 user 维度。
- 结果：「用户自配模型」在产品层面失效于主要 AI 路径。

### 2.3 脑图业务数据与渲染数据未分离（P1）
- `MindMapView` 保存时同一对象同时充当 `map_data` 与 `structure`；接口层已预留 4 参数。
- 影响版本快照失真、「恢复历史版本」只恢复业务树。

### 2.4 用例生命周期不完整（P1）
- 无版本管理、无执行结果记录链路（仅旧表一个 `test_result` 字段可手工改）。
- 生成时 `case_no` 按存量计数递增，重复生成会冲突；`invalid` 用例仍落库。

### 2.5 需求事实与功能层级缺失（P1）
- `analyze_requirements` 不调用 LLM；无 `analyze_function_hierarchy` 节点。
- **状态**：✅ 已于 2026-11-23 补齐：新增层级节点（11/11），需求事实改用用户模型抽取并落库，失败自动降级。
- 需求事实（业务规则/页面组件/交互）未独立建模，只作为测试点字符串。

### 2.6 安全与隔离（P0）
- token 可伪造；多接口无 user 过滤；工作流任务无所有权校验。

---

## 3. 前后端断链

| 后端能力 | 状态 | 前端 |
|---|---|---|
| `/requirements/*` | 有实现、无隔离 | 仅孤儿页 Requirements.vue |
| `/bugs/*` | 有实现、无隔离 | 无调用 |
| `/changes/*` | 有实现、无隔离 | 无调用 |
| `/ui-tests/*` | 有实现、不落库 | 仅孤儿页 |
| `/deep-analysis/*` | 有实现、内存态 | 仅孤儿链路 |
| `/workflows/*`（旧编排器） | 有实现 | 无调用 |
| `/testcases/generate`（comprehensive） | 有实现、不落库 | 仅孤儿页 |
| `/testcases`（旧 CRUD，testcase.py） | 未注册 | 不可达 |
| `/workflow/graph/*` | 完整实现 | 仅隐藏页 MindMapReview |
| `/workflow/cases*` | 完整实现 | 仅隐藏页 WorkflowCases |
| `/generate/*`（GenerateTest） | 前端模拟 | 5 条路由可达 |

---

## 4. Agent 工作流缺口

| 缺口 | 说明 | 证据 |
|---|---|---|
| 缺 1 个节点 | ~~`analyze_function_hierarchy` 未实现~~ ✅ 已补齐 | `graph.py` |
| 需求分析非 AI | ~~节点只做数据转换~~ ✅ 已接入用户模型并降级 | `nodes.py` |
| Agent 无法用用户模型 | BaseAgent 无 user_id | `base_agent.py#L134-L156` |
| JSON 容错弱 | 解析失败静默丢批；Agent 依赖 3 次重试 | `nodes.py#L319-L336` |
| Prompt 治理缺失 | yaml 未使用，Prompt 硬编码 | `integrations/llm/prompts.py` |
| UI Agent 脱离框架 | 重写 execute，无重试/度量 | `ui_test_generator_agent.py#L339-L347` |
| 无节点级重试 | 仅按批 continue | `nodes.py#L393-L445` |

---

## 5. 模型配置缺口

| 能力 | 状态 |
|---|---|
| 配置 CRUD / 加密 / 掩码 / 所有权 | DONE |
| 连接测试 | DONE（SSRF 需收敛） |
| 文本模型注入（线性） | DONE |
| 文本模型注入（LangGraph / Agent） | DONE（2026-11-23：请求上下文 + 节点绑定） |
| 视觉模型注入 | DONE（线性） |
| 结构化输出强校验 | 缺失（无 Pydantic 输出模型） |
| 任务级模型路由 / Demo 模式 | NOT_IMPLEMENTED |
| Ollama | 目录占位 `planned` |

---

## 6. 数据库与模型缺口

| 缺口 | 现状 |
|---|---|
| 双模型体系 | `core/models`(Pydantic) 与 `data/entities`(SQLAlchemy) 平行维护 |
| 空目录承诺 | `core/repositories`、`core/schemas`、`api/v1` 为空 |
| 外键缺失 | 项目/需求/分析/脑图/用例无 FK，删除留孤儿 |
| 用例表分裂 | 旧表缺 V2 字段，新表无 project_id |
| 多库并存 | 4 个 SQLite 文件，口径需统一 |
| 迁移覆盖 | 单 head、可建全量库；但权限类约束（唯一键）需补 |

---

## 7. 思维导图缺口

| 能力 | 状态 |
|---|---|
| simple-mind-map 渲染/编辑/撤销 | DONE |
| 稳定业务 ID | PARTIAL（缺失时随机兜底 `MindMapView.vue#L109`） |
| 业务树 ↔ 渲染树适配 | 适配层 DONE，页面未使用 |
| 保存 → 版本 → 回显 | DONE |
| 未保存离开保护 | NOT_IMPLEMENTED |
| 用户确认测试范围 | DONE（MindMapReview + LangGraph confirm） |
| 确认后恢复同一工作流 | DONE（Command resume，不重跑上游） |
| 版本快照完整性 | PARTIAL（渲染快照=业务树） |

---

## 8. 用例生成缺口

| 能力 | 状态 |
|---|---|
| 读取用户确认版本 | DONE（`workflow_mind_maps.current_version_id` / is_confirmed） |
| 方法选择 | DONE 但基于关键词规则（`test_method_engine`） |
| 动态数量推导 | DONE（测试点→方法→场景→数量，可审计；每方法上限 6） |
| 分批生成 | DONE（按主/子功能） |
| 6 项质量校验 | DONE |
| 定向修复 | PARTIAL（仅补缺失点 1 轮） |
| 重复用例检测 | DONE（规则校验内） |
| 编号唯一性 | PARTIAL（count 递增） |
| 来源关联 | DONE（新表 source_refs） |
| 执行结果 | PARTIAL（字段存在，无执行链路） |

---

## 9. 测试覆盖不足

- 无安全类测试：token 伪造、越权、跨用户列表。
- 无模型注入测试：无法证明「用户配置生效」。
- 无脑图快照/回显一致性测试。
- 前端无页面/路由/store 测试；E2E 脚本未执行。
- 45% 后端行覆盖率；核心路由（testcases.py）覆盖依赖旧测试。

---

## 10. 架构技术债

1. 三套工作流（`main_orchestrator` / `graph` / `state_graph`）+ 三套用例生成入口。
2. 两套 Redis、两套脑图实现、两套用例表、双依赖模块。
3. 路由直写 ORM、三处直接 `session_scope`，事务口径不统一。
4. `integrations → services` 与 `agents → services` 的反向依赖。
5. 根目录遗留脚本、`SOURCE_EXTRACT/` 源码副本、7 个孤儿页面。
6. 部署配置三处漂移；Celery 无代码无依赖。

---

## 11. 模块处置建议

### 保留（作为 V2 主干）
- `orchestrator/graph/*`、`services/test_planning_service.py`、`services/workflow_service.py`（脑图/上传部分）、`services/llm_provider_service.py` + `llm_config_resolver.py`、`data/entities/workflow_entity.py`、`frontend/src/components/mind-map/*`、`migrations/*`。

### 整合
- 用例读写统一到 `workflow_test_cases`（或为旧表补齐 V2 字段并迁移）。
- `api/routes/testcases.py` 的库/回收站/审计能力与 `workflow_cases.py` 合并为单一用例域服务。
- `test_method_engine` 与 `test_planning_service` 合并为「方法选择 + 数量规划」单一模块。
- `mind_map_service` 与 `workflow_service` 脑图构建逻辑合并。

### 废弃
- `api/routes/testcase.py`（未注册）、`core/state_graph.py`、`core/repositories`/`core/schemas` 空目录、`agents/{bug_correlator,requirement_parser,test_generator}` 空目录、`integrations/{database,notification,test_platform,vector_db}` 空目录、`SOURCE_EXTRACT/`、根目录 `test_*.py` 探针脚本、`GenerateTest.vue` 与 `/generate/*` 路由、旧 `components/MindMapEditor.vue` 与 `RequirementWorkflow.vue`、`services/redis_cache.py` 与 `utils/redis_cache.py` 之一、`config/prompts.yaml` 或改为真实 Prompt 源。

### 重构
- 鉴权：签名 token + 统一 `get_current_user`。
- 用例域：单表 + 版本 + 执行记录 + 项目外键。
- Agent：注入 user_id、结构化输出、统一执行框架。
- 部署：统一 `.env` 变量名、数据库驱动、移除无效 worker。
- 前端：路由收敛、i18n 落地、http 层统一。

---

## 12. 待确认（UNVERIFIED）

- 真实 LLM Key 下脑图/用例生成质量与失败率。
- `needs_user_input` 终止后再次 confirm 的行为。
- 生产容器当前运行的代码版本是否与仓库一致。
- 主动登出后前端缓存清理是否完整。
- Windows 下 alembic 二次迁移失败是否在 Linux CI 复现。
