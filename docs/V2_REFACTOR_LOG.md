# V2 重构过程记录

> 本文是**历史归档**，记录 2026-11 的 V2 重构阶段与当时的验证基线。
> 其中的测试数字与"尚未完成"项均属当时状态，**不代表当前**。
> 当前状态以 `docs/IMPLEMENTATION_STATUS.md` 与 `PROJECT_STRUCTURE.md` 为准。

## 阶段完成情况（记录于 2026-11-14）

| 阶段 | 状态 | 关键落地 |
|---|---|---|
| P0 审计 | 已完成 | `docs/CODEBASE_AUDIT.md`、`docs/REFACTOR_GAP_ANALYSIS.md` |
| P1 测试基线 | 已完成 | 测试可全量执行；修复 user_id 缺失、枚举/字段契约等真实缺陷 |
| P1-5 追溯数据契约 | 已完成 | `mindmap_versions` 表、4 个追溯字段、幂等迁移脚本 |
| P2 脑图 PoC | 已完成 | simple-mind-map 0.14.0-fix.3（MIT），`/mindmap-poc` |
| P3 LangGraph 工作流 | 已完成 | `orchestrator/graph/`、`/api/v1/workflow/graph/*`、SQLite checkpointer |
| P4 规划与生成 | 已完成 | `services/test_planning_service.py`、分批生成、6 项校验、用例 CRUD |
| P5 Alembic 基座 | 已完成 | `migrations/env.py` 对齐真实 ORM，基线迁移，全新库与 ORM 结构一致 |

当时的验证基线：后端 `pytest` 148 passed / 3 skipped，前端 `vue-tsc` + `vite build` 通过。
随后（2026-11-20）更新为 190 passed / 3 skipped，覆盖率 45%。

## 设计资料索引

- `docs/REQTESTAUTOAGENT_V2_ARCHITECTURE.md`：产品流程、目标架构、Agent 工作流、数据模型、动态用例规划、API、阶段计划与验收标准。
- `docs/SIMPLE_MIND_MAP_INTEGRATION.md`：simple-mind-map 的结构、API、数据持久化方式及 Vue 3 集成方案。
- `docs/CODEX_REFACTOR_PROMPT.md`：交给 Codex 的分阶段审计与重构提示词。
- `docs/TREA_DEEPSEEK_V4_1_FLASH_PROMPT.md`：适配 Trea + DeepSeek-V4.1-Flash 的修改总提示词。

## 立项时的推荐流程（已执行完毕）

1. 将 `docs/` 目录放入现有项目根目录。
2. 先只做代码审计，生成 `CODEBASE_AUDIT.md` 与 `REFACTOR_GAP_ANALYSIS.md`。
3. 人工确认数据库、依赖、接口兼容与阶段计划。
4. 先完成 simple-mind-map 的 Vue 3 PoC。
5. 再做思维导图领域模型、版本保存与 LangGraph 人工审核工作流。
6. 最后实现测试规划、分批用例生成与质量校验。

## 重要说明

这些文档是基于初版 README 与讨论形成的目标设计，并非对完整源码的审计结论。
任何与现有代码冲突的内容都要先记录差异，不能盲目覆盖。实际执行结果与差异见 `docs/audit/`。
