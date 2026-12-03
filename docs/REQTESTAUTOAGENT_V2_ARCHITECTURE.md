# ReqTestAutoAgent V2 技术架构与重构需求

> 文档状态：V2 目标方案（待结合现有源码校准）  
> 适用对象：产品、后端、前端、AI Agent、Codex 等代码智能体  
> 原则：先审计现有代码，再增量重构；不得仅凭本文假设现有模块已经实现。

## 1. 项目定位

ReqTestAutoAgent 是一个需求驱动的智能测试设计与管理平台。用户上传需求文档和/或 UI 原型图，AI 分析需求并形成可编辑的测试点思维导图；用户确认后，AI 按功能层级规划测试覆盖、动态估算用例数量、生成结构化测试用例，并支持全生命周期管理。

核心闭环：

1. 上传需求文档、UI 原型图。
2. 解析文档和视觉信息，抽取有来源依据的需求事实。
3. 生成测试点思维导图。
4. 用户在线编辑、保存并确认思维导图。
5. Agent 根据确认后的树结构识别主功能、子功能、测试点。
6. Agent 规划测试方法、测试场景及预计用例数量。
7. 按子功能/测试点分批生成用例。
8. 自动校验覆盖、重复、可执行性和依据。
9. 用户在线增删改查测试用例，记录版本和执行结果。

**思维导图是已确认测试范围的核心依据**。后续 Agent 不得静默改变用户确认的范围；如发现歧义或缺漏，应提出待确认建议。

## 2. 当前初版技术（来自现有 README）

README 声明的技术包括：

- 后端：FastAPI、SQLAlchemy、SQLite（WAL）、Redis（可选）、LangChain、FAISS。
- 前端：Vue 3、TypeScript、Element Plus、Pinia、Vite。
- 模型：OpenAI。
- 功能描述：PDF/Word/Markdown 解析、等价类/边界值/场景法用例生成、FAISS 历史 BUG 检索、需求变更检测、GitActions 同步、认证和权限。
- 目录：`frontend/`、`api/`、`services/`、`data/`、`agents/`、`integrations/`、`config/`、`utils/`、`tests/`、`scripts/`、`docs/`。

README 中数据库信息不一致：技术表列 SQLite，但环境要求又列 MySQL 8.0。重构前必须检查实际代码、配置、迁移和部署文件，确认唯一真实数据库方案。不要未经评估直接换库。

## 3. 目标架构

### 3.1 前端

保留 Vue 3 + TypeScript + Element Plus + Pinia + Vite。

新增/完善：
- 文件上传与文档预览。
- 原型图/需求资料列表。
- 思维导图编辑器封装组件。
- 思维导图版本、保存状态和确认操作。
- 测试用例数据表格，支持分页、筛选、排序、批量操作、编辑。
- Agent 任务进度、错误、重试和结果摘要展示。

思维导图库优先评估 `simple-mind-map`（wanglin2/mind-map）。它是框架无关的 JavaScript SVG 思维导图库，仓库还包含 Vue 2 + Element UI 的示例 Web 应用。**不要将其 Vue 2 示例应用整体搬进 Vue 3 项目**；应只集成核心 npm 库，在现有 Vue 3 页面中封装适配层。仓库 README 标注该开源库处于低维护状态，必须先做兼容性、依赖、安全和许可证评估，并固定版本。

官方资料：
- https://github.com/wanglin2/mind-map
- https://wanglin2.github.io/mind-map-docs/
- 数据持久化：https://wanglin2.github.io/mind-map-docs/course/course18.html
- 实例 API：https://wanglin2.github.io/mind-map-docs/api/constructor/constructor-methods.html

### 3.2 后端

保留 FastAPI、SQLAlchemy、Pydantic。数据库迁移使用 Alembic（2026-11-14 已修复迁移基座：`target_metadata` 指向真实 ORM，支持 SQLite batch 模式）。

职责边界：
- `api/`：HTTP 路由、请求响应模型、鉴权。
- `services/`：应用业务流程、权限、版本、任务管理。
- `data/entities/`：ORM 实体。
- `data/repositories/`：数据库访问。
- `agents/`：Agent 节点和工作流，不直接耦合 HTTP 请求。
- `integrations/`：模型、文档解析、向量检索、文件存储。
- `utils/`：通用工具，不承载业务逻辑。

### 3.3 AI 工作流

建议采用 LangGraph StateGraph 管理可恢复的阶段式工作流；LangChain 继续用于模型、提示词和工具集成。不要将多个 Agent 设计成自由聊天群。优先使用单个图中的职责明确节点，只有确有独立工具/上下文需求时才拆分 Agent。

节点建议：
1. `parse_sources`：文档解析、页面/图片切片、OCR。
2. `analyze_requirements`：提取需求事实、业务规则、页面组件、交互、约束、疑问。
3. `generate_test_points`：生成有来源引用的测试点树。
4. `human_review_interrupt`：等待用户编辑并确认树。
5. `normalize_mindmap`：验证节点类型、层级、ID、引用。
6. `analyze_function_hierarchy`：确定主功能/子功能/测试点映射。
7. `plan_test_coverage`：选择适用测试设计方法、规划场景与用例数。
8. `generate_cases_by_subfunction`：分批生成用例。
9. `validate_cases`：检查覆盖、重复、字段完整性、依据和步骤质量。
10. `repair_missing_cases`：只补充明确缺失项，设定最大重试次数。
11. `persist_results`：保存用例、版本和任务状态。

LangGraph 的 interrupt/checkpoint 适合用户审核：生成思维导图后暂停；后端保存 `thread_id` 和 checkpoint；用户修改并确认后，使用同一个工作流线程恢复。生产环境必须使用持久化 checkpointer。不要把前端页面打开状态当作工作流状态。

参考：https://docs.langchain.com/oss/python/langgraph/interrupts

### 3.4 多模态输入

需求文档：
- PDF：PyMuPDF 等提取文本、页面和表格；扫描 PDF 走 OCR。
- DOCX：python-docx。
- Markdown：Markdown parser。
- 图片：支持图像输入的 Vision LLM；OCR 可作为补充。
- 文件原件放对象存储或现有文件服务；数据库只保存元数据、存储 key、哈希和解析状态。

重要约束：
- UI 图可说明可见组件和布局，不可单独证明隐藏业务规则。
- 需求明确陈述优先级高于模型推测。
- 每条抽取事实记录来源：文件 ID、页码/图片 ID、区域或文本片段。
- 推测、歧义、缺失规则应标记 `needs_confirmation`，不能伪装成事实。

## 4. 核心领域模型

### 4.1 思维导图业务模型与渲染模型分离

思维导图库使用自己的渲染 JSON（例如根节点 `data` + `children`，并包含 `uid`、样式等）。业务层应维护稳定、与 UI 库无关的规范化节点模型，再由适配器转换为 simple-mind-map 的数据格式。

推荐节点字段：
- `id`：服务端生成的稳定 UUID。
- `parent_id`：父节点 ID。
- `mindmap_id`、`version_id`。
- `node_type`：`root` / `main_function` / `sub_function` / `test_point` / `test_scenario`。
- `title`、`description`。
- `sort_order`。
- `source_refs`：需求事实/文档来源引用。
- `origin`：`ai` / `user`。
- `status`：`draft` / `confirmed` / `needs_confirmation`。
- `created_at`、`updated_at`。

业务层级建议：
- 根节点：项目/功能主题。
- 主功能：一级功能域。
- 子功能：主功能下的可管理子功能。
- 测试点：需要覆盖的测试关注点。
- 测试场景：可选层级；复杂测试点才拆分，不强制每条分支都具有相同深度。

每个节点必须有稳定 ID。节点的画布坐标、颜色、主题、缩放和布局属于 `view_config`/渲染快照，不是业务语义。拖动节点位置不应自动改变其业务父子关系；只有明确执行“移动到某父节点”才改变树结构。

### 4.2 思维导图版本

建议：
- `mindmaps`：导图元信息，关联 project、source set、当前版本、状态。
- `mindmap_versions`：每次保存的不可变快照，包含 `tree_json`、`render_json`、版本号、创建人、变更摘要、是否已确认、确认时间。
- `mindmap_nodes`：可选规范化节点表；如果采用快照优先，也可由 JSON 快照派生节点索引。选型应结合查询需求，避免双份数据不一致。
- 保存时做乐观锁（`version`/`updated_at`）检查，防止覆盖他人更新。
- 自动保存可防止丢失；“确认并继续”必须是显式操作。

### 4.3 测试用例模型

用户可见字段必须包含：
1. 测试用例编号
2. 主功能
3. 子功能
4. 优先级
5. 用例标题
6. 用例预设条件
7. 测试用例步骤
8. 预期结果
9. 测试结果

建议内部字段：
- `id`、`project_id`、`generation_task_id`
- `test_point_id`、`mindmap_version_id`
- `source_refs`
- `case_version`、`created_by`、`updated_at`
- `status`（草稿/待审核/已确认/已废弃）
- `deleted_at`（可软删除）

测试步骤存为结构化数组，而非不可解析的大段文本，例如：
`[{step_no:1, action:"输入账号", expected:"输入框显示账号"}]`。
若产品决定预期结果只在用例级展示，也应保留步骤数组和用例级 expected_result 的清晰约定。

测试结果初始为 `未执行`，后续执行记录应独立存储，避免每次执行覆盖历史。优先级可使用 P0/P1/P2/P3，但应有团队定义。

## 5. Agent 自主规划用例数量

不要让模型只凭感觉输出一个总数，也不要把“每个测试点固定生成 N 条”作为规则。

采用“测试点级规划 + 场景枚举 + 用例生成 + 覆盖校验”：

1. 读取用户确认的所有叶子测试点。
2. 对每个测试点分析适用测试设计方法：等价类、边界值、决策表、状态迁移、场景法、错误推测等。方法必须按测试点性质选择，不强行套用。
3. 识别输入维度、约束、状态、角色、前置条件、业务分支、异常路径。
4. 生成场景清单，每个场景有唯一 `scenario_id`、依据、方法、风险、预计用例数和数量理由。
5. 汇总得到预计用例数；去重后再生成。
6. 按子功能/测试点分批生成，限制单次上下文长度。
7. 通过校验器检查测试点覆盖、场景覆盖、重复、步骤可执行性、预期结果可验证性、来源依据。
8. 只对明确缺失项定向补生成，限制修复轮数；无法确定的业务规则返回待确认项。

规划输出示例：
```json
{
  "test_point_id": "stable-node-id",
  "applicable_methods": ["equivalence_partitioning", "boundary_value_analysis"],
  "scenarios": [
    {
      "scenario_id": "scenario-001",
      "title": "输入低于最小长度的密码",
      "basis": ["requirement-fact-12"],
      "priority": "P1",
      "estimated_case_count": 1
    }
  ],
  "estimated_case_count": 1,
  "reason": "需求明确规定密码最小长度；需要覆盖无效边界"
}
```

示例中的规则和数量仅作结构说明，真实项目不得凭空补充需求约束。

关键质量指标：
- 测试点覆盖率：有至少一条有效用例关联的已确认测试点比例。
- 场景覆盖率：已规划场景中被用例覆盖的比例。
- 重复率：语义重复用例比例。
- 依据完整率：具有来源或明确推导依据的用例比例。
- 可执行性审核通过率：前置条件、步骤、预期结果完整且可验证的比例。

数量不是质量目标。禁止为凑数制造重复或无依据用例。

## 6. 来源追溯与需求变更

- 每个 requirement fact 记录来源文件、页码/图片、文本片段/区域。
- 每个 test point 关联一个或多个 requirement fact。
- 每个 test case 关联 test_point、mindmap_version 和 source_refs。
- 用户修改节点后，通过稳定 node ID 和版本差异计算受影响节点。
- 仅对受影响测试点的用例标记 `needs_review`；不得自动覆盖已人工编辑的用例。
- 允许用户选择局部重新生成、保留原用例、比较差异和接受新版本。

## 7. API 建议

具体路径应与现有 API 风格兼容，先审计现有接口再确定最终路由。

- `POST /api/v1/projects/{project_id}/sources`：上传资料。
- `GET /api/v1/projects/{project_id}/sources`：资料列表。
- `POST /api/v1/projects/{project_id}/analysis-tasks`：启动分析任务。
- `GET /api/v1/tasks/{task_id}`：任务状态和进度。
- `GET /api/v1/mindmaps/{mindmap_id}`：读取当前思维导图。
- `GET /api/v1/mindmaps/{mindmap_id}/versions`：版本列表。
- `POST /api/v1/mindmaps/{mindmap_id}/versions`：保存快照。
- `POST /api/v1/mindmaps/{mindmap_id}/confirm`：确认并恢复工作流。
- `POST /api/v1/mindmaps/{mindmap_id}/reanalyze`：按用户授权重新分析。
- `GET /api/v1/testcases`：筛选查询。
- `POST /api/v1/testcases`：手动新增。
- `PATCH /api/v1/testcases/{id}`：编辑。
- `DELETE /api/v1/testcases/{id}`：删除/软删除。
- `POST /api/v1/testcase-generation-tasks`：启动生成。
- `GET /api/v1/testcase-generation-tasks/{id}`：生成状态。
- `POST /api/v1/testcase-generation-tasks/{id}/retry`：失败任务重试。

耗时任务使用轮询或 SSE 显示进度；WebSocket 不是第一阶段强制项。

## 8. 任务状态与可靠性

任务状态建议：
`pending` → `parsing` → `analyzing` → `mindmap_review` → `planning` → `generating` → `validating` → `completed`。
异常状态：`failed`、`cancelled`、`needs_user_input`。

- 生成任务必须幂等，避免重复提交产生重复用例。
- 每个 Agent 节点记录输入/输出摘要、模型、耗时、token/成本（若可用）、错误。
- 对模型调用设置超时、有限重试和退避。
- checkpoint 与业务数据库状态要有一致性策略。
- 生产 checkpointer 使用持久化存储；开发可使用内存实现。
- 不记录 API Key、密码或完整敏感数据到日志。

## 9. 建议实施阶段

### P0：代码审计与基线
- 检查真实目录、数据库、API、Agent、测试和依赖。
- 画出现有调用链。
- 运行现有测试并记录基线。
- 输出差距清单；不要先大规模改代码。

### P1：领域模型与思维导图 MVP
- 定义规范化 mindmap schema。
- 集成 simple-mind-map 核心库并封装 Vue 3 组件。
- 完成读取、编辑、保存、版本快照和确认。
- 后端校验节点 ID、类型、父子关系和版本冲突。

### P2：LangGraph 人工审核工作流
- 需求解析 → 测试点树 → interrupt → 用户确认 → 恢复。
- Checkpoint 持久化。
- 任务状态和进度可见。

### P3：测试规划和用例生成
- 功能层级归一化。
- 测试方法选择和场景规划。
- 动态估算数量。
- 分批生成、校验、定向修复。
- 测试用例 CRUD 和版本。

### P4：多模态和增强
- UI 原型视觉解析、OCR。
- 来源追溯。
- 局部变更影响分析。
- BUG RAG、导入导出和测试平台同步。

## 10. 验收标准

1. 用户可上传至少一种需求文档或原型图片，系统能记录文件元数据和解析状态。
2. Agent 生成带稳定 ID、类型和来源引用的思维导图 JSON。
3. Vue 3 页面可编辑节点，支持增删改、移动层级和保存。
4. 刷新页面后可恢复已保存版本；可查看和恢复历史版本。
5. 用户明确确认后，Agent 从 checkpoint 恢复，不重复执行前序模型分析。
6. 主功能、子功能和测试点可追溯到确认版思维导图节点。
7. Agent 先生成测试规划，再按子功能生成用例。
8. 用例数量来自场景规划，不是固定每点条数或用户输入的总数。
9. 每条生成用例具有必需字段，并关联 test_point_id 和 mindmap_version_id。
10. 校验器能报告未覆盖测试点、重复用例、无依据规则和字段缺失。
11. 用户可对用例执行查询、新增、编辑、删除。
12. 有单元测试、API 集成测试和至少一条端到端主流程测试。

## 11. 非目标与约束

- 第一阶段不实现真实浏览器自动化执行；“测试结果”先作为管理字段。
- 不要求第一阶段多人实时协同编辑。
- 不强制第一阶段引入 Celery；可先用可靠的后台任务方案，任务量增加后再迁移。
- 不强制数据库迁移到 PostgreSQL；先查清现有 MySQL/SQLite 实际情况。
- 不将 simple-mind-map 自身的节点树 ID 直接当成领域 ID，除非经过验证并明确保证稳定。
- 不将 AI 推断伪装成用户需求。
- 不覆盖用户手动编辑的用例。
