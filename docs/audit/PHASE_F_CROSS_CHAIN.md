# 阶段 F：跨模块调用链交叉验证

> 审计时间：2026-11-23
> 方法：把阶段 A–E 的分模块结论按真实业务链路串起来，每一环都要求「前端入口 → API → Service → 数据表 → 前端落点」可追溯；对每条链标注断点。
> 未验证项明确标记 UNVERIFIED。

---

## 1. 链路一：登录与鉴权

```
Login.vue（原生 fetch：验证码/短信/邮箱/注册）
  └─> userStore.login → POST /api/v1/auth/login
        └─> AuthService.authenticate → UserRepository → users 表
              └─> _generate_token → "{user_id}.{uuid}"
                    └─> localStorage → utils/http.ts 自动附 Bearer
                          └─> main.py 中间件（仅检查前缀）
                                └─> 路由 get_current_user_id → AuthService.verify_token（查库）
```

断点：
1. token 无签名、无过期；`verify_token` 只切分取 user_id 查库（`auth_service.py#L210-L243`）→ **可伪造**。
2. `Login.vue` 走原生 `fetch`，不经过 http.ts 的 401 清理逻辑（`Login.vue#L91-L523`）。
3. `api/routes/workflow.py#L19-L25` 完全绕过上述鉴权。

---

## 2. 链路二：项目管理

```
ProjectListView / DashboardView
  └─> GET /api/v1/projects（Depends(get_current_user_id)，按 user 过滤）
        └─> ProjectRepository → projects 表
  └─> GET /api/v1/projects/stats
        └─> 路由内直查 RequirementModel / TestCaseEntity（project_id + user_id）
```

断点：
1. 路由直接操作 ORM（`api/routes/project.py#L234-L260`），绕过 Service 层。
2. 删除项目只删自身，关联需求与用例保留（`project.py` DELETE 文档字符串自述）；且这些表**没有外键**，数据残留无法被约束发现。

---

## 3. 链路三：需求上传与解析

```
NewProjectView / AnalysisView
  └─> POST /api/v1/workflow/upload（multipart）
        └─> workflow.get_user_id()（伪解析 token）
              └─> WorkflowService.ingest_file / ingest_text（workflow_service.py#L245-L275）
                    ├─ utils/document_parser（PDF/Word/Markdown）或 LLM 视觉（图片）
                    ├─ _extract_test_points_from_text → _llm_for(user_id)
                    └─ _persist_analysis → workflow_analyses 表（含 test_points JSON）
```

结论：链路真实存在，用户模型配置在线性链路上生效。
断点：上传用户身份来自未校验的 token，可写入任意用户名下。

---

## 4. 链路四：脑图生成 / 保存 / 版本

```
AnalysisView → POST /workflow/analyze/{id}/mindmap
  └─> WorkflowService.build_mindmap → _build_mindmap_from_llm(_llm_for(user_id))
        └─> _normalize_tree（补 node_id/level/order）→ WorkflowMindMapEntity / workflow_mind_maps
MindMapView → GET /workflow/mindmap/{id} → getBusinessTree() → simple-mind-map 渲染
  └─> 编辑后 1500ms 自动保存 → PUT /workflow/mindmap
        └─> WorkflowService.save_mindmap
              ├─ 更新 workflow_mind_maps
              └─> _create_mindmap_version → mindmap_versions（含 version_no/change_summary）
版本面板 → GET /workflow/mindmap/versions → GET /workflow/mindmap/versions/{id} → 回显
```

结论：生成→编辑→保存→版本→回显链路 **DONE**。
断点：
1. 前端 `saveMindmap(analysisId, data, data, summary)` 把业务树同时当渲染快照（`MindMapView.vue#L322`），版本快照失真。
2. 缺失 node_id 时用随机 ID 兜底（`#L109`），跨保存节点身份可能漂移。
3. 无未保存离开保护。

---

## 5. 链路五：人工确认与 LangGraph 用例生成（V2 目标链）

```
MindMapReview → POST /workflow/graph/start
  └─> WorkflowGraphService.start_workflow → graph.invoke
        parse_sources → analyze_requirements → generate_test_points
          └─> interrupt(mindmap payload)  ← 此时用户编辑
MindMapReview → GET /workflow/graph/{task}（轮询/进入审核）
  └─> POST /workflow/graph/{task}/confirm {decision: confirm|edit, map_data}
        └─> Command(resume) →
              normalize_mindmap → 写确认版 mindmap_versions(is_confirmed=True)、旧用例 needs_review
              plan_test_coverage（规则引擎）
              generate_cases_by_subfunction（分批 LLM）
              validate_cases → repair_missing_cases（≤1 轮）→ persist_results
        └─> workflow_test_cases（含 test_point_id/mindmap_version_id/source_refs）
```

结论：这是**唯一真正实现目标 11 节点中 10 个的业务链**；checkpointer、interrupt/resume、补生成、落库均有代码证据。
断点：
1. 缺 `analyze_function_hierarchy` 节点。
2. 生成用例 `get_llm_client()` 未传 user_id（`nodes.py#L341`）→ 使用全局模型。
3. 任务查询/确认不校验任务所有者（IDOR）。
4. 生成结果只写 workflow_test_cases，**TestCasesView 不读取该表**；用户需进入隐藏页 `/workflow-cases` 才能看到（见链路六）。

---

## 6. 链路六：测试用例查询与管理（核心断链）

实际存在**两套互不相通的用例数据**：

| 阶段 | 读取/写入表 | 前端入口 |
|---|---|---|
| AI 生成（线性） | `workflow_test_cases`（WorkflowTestCaseEntity） | TestCasesView「AI 生成」按钮 → `workflowApi.generateTestcases` |
| AI 生成（LangGraph） | `workflow_test_cases` | MindMapReview 确认后；查看需 `/workflow-cases` |
| 页面展示/编辑/删除/回收站 | `test_cases`（TestCaseEntity） | TestCasesView → `/testcases/library*` |
| 复制粘合 | 前端把生成结果 `batchCreateLibrary` 再写入 `test_cases` | `TestCasesView.vue#L610/L641` |

```
TestCasesView
  ├─> GET /testcases/library → TestCaseRepository → test_cases(旧) ✅ 用户隔离
  ├─> PUT /testcases/library/{id} / DELETE / batch-delete → 旧库（软删+审计）
  └─> POST /workflow/analyze/{id}/testcases → WorkflowService.generate_testcases
        └─> WorkflowTestCaseEntity(新表) → 返回前端
              └─> 前端 batchCreateLibrary 复制到旧表（两表无外键/无映射关系）
```

断点（P1）：
1. 生成落库表与页面维护表不是同一张表，靠前端复制粘合；复制后 `test_point_id / mindmap_version_id / generation_task_id / source_refs` 全部丢失（旧表无这些列）。
2. `WorkflowService.generate_testcases` 内部 `_replace_testcases` 会替换旧生成结果，而页面里的副本不会被同步 → 数据双写不一致。
3. LangGraph 生成结果没有任何入口进入 TestCasesView。
4. `TestCaseDetail` 使用无鉴权的旧 `GET /testcases/{id}`。

---

## 7. 链路七：LLM 配置

```
ProviderView → /api/v1/llm/providers（CRUD / test，全部带 user_id）
  └─> LLMProviderService → llm_provider_configs（Fernet 加密 + 掩码）
        └─> LLMConfigResolver.resolve_provider_settings
              └─> get_llm_client(user_id) → ChatOpenAI
                    ├─ WorkflowService 线性链路 ✅
                    ├─ LangGraph 生成 ❌（未传 user_id）
                    └─ 全部 Agent ❌（BaseAgent 无 user_id）
```

结论：「配置可用，注入不完整」是模型管理模块的核心事实。

---

## 8. 链路八：需求 / BUG / 变更 / UI 测试（旁路）

```
requirements 路由 → RequirementModel（仅创建带 user_id，其余 5 个接口无隔离）
bugs 路由        → BugModel（仅创建带 user_id，其余 6 个接口无隔离）
changes 路由     → ChangeDetectionService（无鉴权，操作任意 requirement_id）
ui-tests 路由    → UITestGeneratorAgent（无鉴权，不落库）
deep-analysis    → IterationManager（无鉴权，内存态）
```

结论：这四组链路**前端无调用**，属于「后端存在但未接入业务闭环」的旁路，且全部缺少用户隔离。

---

## 9. 数据关系实况（外键扫描结果）

- 仅旧用例体系存在外键：`test_case_suites.suite_id/test_id`、`test_case_executions.test_id/run_id`、`test_case_audits.test_id`。
- **以下关系全部没有外键约束**：
  - `requirements.project_id` → `projects`
  - `workflow_analyses` → `requirements` / `projects`
  - `workflow_mind_maps.analysis_id` → `workflow_analyses`
  - `mindmap_versions.analysis_id` → `workflow_analyses`
  - `workflow_test_cases.analysis_id / mindmap_version_id / test_point_id` → 上游
  - `test_cases.project_id` → `projects`
- 结论：项目/需求/脑图/用例的「逻辑外键」全靠应用代码维护；删除项目保留关联数据，删除需求不清理分析/脑图/用例。

---

## 10. 交叉验证结论

| 目标业务流程环节 | 端到端是否连通 | 关键断点 |
|---|---|---|
| 登录 | 连通但不安全 | token 可伪造 |
| 项目管理 | 连通 | 路由直写 ORM，删除留孤儿 |
| 上传解析 | 连通 | 身份来自伪 token |
| 需求分析→测试点 | 连通（线性） | 无独立事实抽取节点 |
| 脑图编辑保存版本 | 连通 | 业务树=渲染快照；无离开保护 |
| 用户确认范围 | 连通（LangGraph） | 无所有权校验 |
| 动态规划用例数 | 连通（规则引擎） | 方法选择依赖关键词 |
| 分批生成用例 | 连通 | 未用用户模型；编号按 count |
| 用例质量校验 | 连通 | invalid 用例仍落库 |
| 用例查询/编辑/删除 | **断链** | 生成表≠展示表，前端复制粘合 |
| 版本管理 | 部分 | 仅脑图有版本；用例无版本 |
| 用例执行结果记录 | 部分 | 旧表有 test_result，页面可改；工作流用例无执行链路 |

**一句话总结**：V2 的「脑图确认 → 规则规划 → 分批生成 → 校验补全 → 落库」主链是真实存在的（10/11 节点），但它的产出停在 `workflow_test_cases`，而用户日常管理的是另一张旧表 `test_cases`；两库之间没有模型映射、没有外键、没有服务层同步，只靠前端一次复制。这是当前项目最核心的业务断链。
