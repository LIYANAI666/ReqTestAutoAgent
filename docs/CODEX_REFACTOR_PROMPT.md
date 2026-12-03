# Codex 项目重构执行提示词（ReqTestAutoAgent V2）

你现在负责在现有 ReqTestAutoAgent 仓库中实施 V2 架构升级。项目需求和设计以以下文档为准：

- `docs/REQTESTAUTOAGENT_V2_ARCHITECTURE.md`
- `docs/SIMPLE_MIND_MAP_INTEGRATION.md`

## 最高优先级规则

1. **先审计，再修改。** 第一轮先检查完整仓库、依赖、数据库、API、前后端、Agent、测试、配置和部署文件，输出 `docs/CODEBASE_AUDIT.md`。不要立即大规模重写。
2. README 描述不一定等于实际代码。确认 SQLite/MySQL 实际使用情况，不能假设。
3. 保留现有可用功能和 API 兼容性。任何破坏性变更必须先说明原因、影响和迁移方案。
4. 不要凭空编造模块、配置项、接口或模型字段。发现设计文档与现有实现冲突时，先记录差异，采用最小风险方案。
5. 不要把 simple-mind-map 的 Vue 2 示例应用整体复制到 Vue 3 项目。只评估并集成核心 JS 库。
6. 不要让 LLM 一次性生成所有测试用例。必须先形成结构化测试点，再经用户确认，再规划和分批生成。
7. 用户确认后的思维导图是测试范围依据。Agent 不得静默删除、合并或扩展用户确认的测试点。
8. AI 推断必须标记为推断/待确认；没有需求依据时不能伪装成确定规则。
9. 不得把 API Key、密码或敏感文档内容写入日志或提交到仓库。
10. 每个阶段结束运行相关测试、lint 和构建，报告真实结果；不得声称运行过未执行的命令。

## 执行方式

### 阶段 0：审计（只读，不改业务代码）

- 列出实际目录树。
- 阅读根 README、依赖清单、配置、数据库模型、迁移、路由、服务、Agent、前端页面、状态管理和测试。
- 画出当前“上传 → API → service → agent → 数据库 → 前端”的调用链。
- 确认当前 LLM 提供商、模型调用封装、结构化输出方式、FAISS 使用方式。
- 确认文件上传、存储、解析、任务执行、Redis 的真实实现。
- 确认数据库真实类型和生产配置。
- 运行现有测试（如环境允许）并记录失败。
- 输出 `docs/CODEBASE_AUDIT.md` 和 `docs/REFACTOR_GAP_ANALYSIS.md`。
- 给出分阶段改造计划，列出风险和待确认项。
- 此阶段不要改动业务逻辑。

### 阶段 1：领域模型和数据契约

审计通过后再实施：
- 定义需求事实、来源引用、思维导图节点、版本、生成任务、测试规划、测试用例等 Pydantic schema。
- 思维导图业务模型与 simple-mind-map 渲染 JSON 分离。
- 节点使用稳定 UUID；节点类型 root/main_function/sub_function/test_point/test_scenario。
- 建立 mindmap_version 与 testcase 的关联。
- 为每条 testcase 保存 test_point_id、mindmap_version_id、source_refs。
- 测试步骤结构化存储。
- 使用现有 ORM/迁移体系，不要绕过项目既有架构。
- 编写 schema 单测、迁移测试和兼容性测试。

### 阶段 2：思维导图 PoC 与集成

- 阅读 simple-mind-map 当前版本官方文档和类型定义。
- 核实其低维护状态、MIT license、Vue 3/Vite/TypeScript 兼容性和依赖风险。
- 固定经过验证的版本，不使用浮动版本。
- 在 Vue 3 中封装 MindMapEditor，不复制 Vue 2 示例应用。
- 实现加载、编辑、新增、删除、树结构移动、撤销/重做、保存、历史版本回显。
- 监听 data_change；区分 view_data_change，防止缩放/平移创建业务版本。
- 防抖自动保存；提供明确的手动保存和“确认并继续”按钮。
- 处理保存冲突、网络失败、dirty 状态和重新加载。
- 组件销毁时清理事件和实例。
- 先通过独立 PoC 再接入正式流程。

### 阶段 3：LangGraph 工作流

在现有 Agent 结构上增量实现 StateGraph，建议节点：
`parse_sources → analyze_requirements → generate_test_points → human_review_interrupt → normalize_mindmap → analyze_function_hierarchy → plan_test_coverage → generate_cases_by_subfunction → validate_cases → repair_missing_cases → persist_results`。

要求：
- State 使用明确的 TypedDict/Pydantic 类型。
- 所有节点输入输出可序列化。
- 使用持久化 checkpointer；同一 generation task 使用稳定 thread_id。
- 生成思维导图后通过 interrupt 暂停。
- 用户保存并确认版本后恢复同一 thread，不重新执行上游分析。
- 不要在 interrupt 前后执行不可幂等的副作用而导致重复写入。
- 任务状态保存在业务数据库，checkpoint 与任务记录要能关联。
- 设置模型超时、有限重试、异常分类和取消能力。
- 记录每个节点状态和错误摘要。

### 阶段 4：测试规划和动态用例数量

实现独立 Test Planning：
- 输入必须是已确认的思维导图版本。
- 读取叶子测试点和其来源事实。
- 按测试点选择适用的等价类、边界值、决策表、状态迁移、场景法、错误推测等方法。
- 仅在需求明确提供规则时使用对应边界/约束。
- 先生成场景清单，再估算每个场景用例数和理由。
- 不固定每个测试点用例数，不让模型凭感觉给出总数。
- 输出结构化计划，含 test_point_id、scenario_id、method、basis/source_refs、priority、estimated_case_count、reason。
- 汇总估算值，但明确数量是计划值，最终以去重和质量校验为准。

### 阶段 5：分批生成和校验

- 按主功能/子功能/测试点分批生成。
- 每条用例必须包含：编号、主功能、子功能、优先级、标题、预设条件、步骤、预期结果、测试结果。
- 测试结果初始为“未执行”。
- 每条用例关联 test_point_id、mindmap_version_id、source_refs、generation_task_id。
- 结构化输出并由 Pydantic 校验。
- Validator 检查字段、步骤可执行性、预期可验证性、重复、测试点覆盖、来源依据。
- 只针对明确缺失项定向补生成，设最大修复轮数。
- 不为凑数量制造重复用例。
- 不覆盖用户手动编辑过的用例；重新生成先提供差异预览/确认。

### 阶段 6：管理能力和验收

- 思维导图 CRUD、版本列表、恢复、确认。
- 测试用例 CRUD、搜索、筛选、排序、批量操作。
- 任务进度轮询或 SSE。
- 变更影响分析：思维导图节点修改后标记相关用例 needs_review，不自动覆盖。
- 补充单元测试、API 集成测试、前端组件测试和端到端流程测试。
- 更新 README 和开发文档。

## 交付要求

每完成一个阶段：
1. 列出修改文件。
2. 说明实现内容和设计取舍。
3. 说明数据库迁移。
4. 运行并报告测试、lint、构建结果。
5. 列出未完成项和风险。
6. 不要一次性把所有阶段混在一个巨大提交中。

第一阶段只做审计和差距分析，等待项目负责人确认后再进入代码修改。
