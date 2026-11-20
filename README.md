# ReqTestAutoAgent V2 重构文档包

本目录包含将初版 ReqTestAutoAgent 升级为需求驱动智能测试设计平台的设计资料。

## 文件说明

- `docs/REQTESTAUTOAGENT_V2_ARCHITECTURE.md`：产品流程、目标架构、Agent 工作流、数据模型、动态测试用例规划、API、阶段计划和验收标准。
- `docs/SIMPLE_MIND_MAP_INTEGRATION.md`：wanglin2/simple-mind-map 项目定位、结构、API、数据持久化方式及 Vue 3 集成方案。
- `docs/CODEX_REFACTOR_PROMPT.md`：交给 Codex 的分阶段代码审计和重构执行提示词。
- `docs/TREA_DEEPSEEK_V4_1_FLASH_PROMPT.md`：适配 Trea + DeepSeek-V4.1-Flash 的项目修改总提示词。

## 当前实施状态（2026-11-14）

V2 重构的 P0–P5 阶段已完成，以下为与代码一致的现状：

| 阶段 | 状态 | 关键落地 |
|---|---|---|
| P0 审计 | 已完成 | `docs/CODEBASE_AUDIT.md`、`docs/REFACTOR_GAP_ANALYSIS.md` |
| P1 测试基线 | 已完成 | 测试可全量执行；修复 user_id 缺失、枚举/字段契约等真实缺陷 |
| P1-5 追溯数据契约 | 已完成 | `mindmap_versions` 表、4 个追溯字段、幂等迁移脚本 |
| P2 脑图 PoC | 已完成 | simple-mind-map 0.14.0-fix.3（MIT），`/mindmap-poc` |
| P3 LangGraph 工作流 | 已完成 | `orchestrator/graph/`、`/api/v1/workflow/graph/*`、SQLite checkpointer |
| P4 规划与生成 | 已完成 | `services/test_planning_service.py`、分批生成、6 项校验、用例 CRUD |
| P5 Alembic 基座 | 已完成 | `migrations/env.py` 对齐真实 ORM，基线迁移，全新库与 ORM 结构一致 |

验证基线：后端 `pytest` **148 passed / 3 skipped**（Python 3.10.11，`.venv310`），前端 `vue-tsc` + `vite build` 通过。

新增页面：`/mindmap-review`（需求转用例）、`/workflow-cases`（AI 生成用例）。

尚未完成：真实 `LLM_API_KEY` 未配置，模型链路未联调；生产容器未同步本轮代码。

启动方式已改为「迁移先行」：应用启动时通过 `data/schema.py` 执行 `alembic upgrade head`，不再使用 `create_all()`。

## 开发环境与测试命令（2026-11-20）

- 后端：`.venv310`（Python 3.10.11），`pytest` 基线 **190 passed / 3 skipped**，覆盖率 45%。
- 前端：`npm run typecheck`、`npm run lint`（ESLint 9 扁平配置）、`npm run test`（Vitest + jsdom，28 条）、`npm run build`。
- 一键回归：`powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify_all.ps1`，依次执行 pytest → typecheck → vitest → build → UI 冒烟。
- UI 冒烟：`tools\e2e\run_ui_smoke.ps1`（自动起停前后端，11 个页面截图与断言），依赖 `.venv310` 中的 `playwright==1.40.0` 与 Chromium。
- 环境变更：`playwright 1.40.0` 固定 `greenlet==3.0.1`，会覆盖原有 3.5.6，仅影响开发环境，已回归通过。
- 前端依赖：ESLint 9 扁平配置使用 `typescript-eslint` + `eslint-plugin-vue`；Element Plus 通过 `unplugin-vue-components` + `unplugin-element-plus` 按需引入（样式仍加载全量 `index.css`），构建产物已拆分，无 900kB 单包。

## 推荐使用方式

1. 将 `docs/` 目录放入现有项目根目录。
2. 先让 Codex/Trea 只做代码审计，生成 `CODEBASE_AUDIT.md` 和 `REFACTOR_GAP_ANALYSIS.md`。
3. 人工确认数据库、依赖、接口兼容和阶段计划。
4. 先完成 simple-mind-map 的 Vue 3 PoC。
5. 再做思维导图领域模型、版本保存和 LangGraph 人工审核工作流。
6. 最后实现测试规划、分批用例生成和质量校验。

> 上述步骤为立项时的计划顺序，实际执行结果见上表。

## 重要说明

这些文档是基于用户提供的初版 README 和讨论形成的目标设计，并非对完整源码的审计结论。执行代码修改前必须检查真实仓库。任何与现有代码冲突的内容都要先记录差异，不能盲目覆盖。
