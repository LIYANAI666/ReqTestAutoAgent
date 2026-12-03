# 架构与调用链（源码可证，2026-12-03 修订）

> 本文所有节点与连线均来自实际源码；未证实的关系不画。
> 修订说明：初版为 2026-11-23 快照，2026-12-03 修正了鉴权中间件、路由数量、
> LangGraph 节点数、`analyze_function_hierarchy` 状态，并移除已下线的旧编排器。
> 配套：[CODEBASE_AUDIT.md](file:///e:/学习课件/ReqTestAutoAgent/docs/CODEBASE_AUDIT.md)、[IMPLEMENTATION_STATUS.md](file:///e:/学习课件/ReqTestAutoAgent/docs/IMPLEMENTATION_STATUS.md)

---

## 1. 当前系统架构

```mermaid
graph TB
  subgraph Browser
    V[Vue3 页面<br/>16 路由 + 7 孤儿页]
    S[Pinia: user / testcaseCache / userDraft]
    H[http.ts: baseURL /api/v1 + Bearer + 401]
  end

  subgraph API["FastAPI (api/)"]
    M[main.py 中间件<br/>HMAC-SHA256 验签 + exp 校验]
    R[routes/ 10 个模块 · 107 个端点]
    D1[deps.py<br/>get_db 不提交]
    D2[dependencies.py<br/>get_db_session 自动提交]
  end

  subgraph Biz["业务与 AI"]
    WS[WorkflowService<br/>线性工作流]
    G[orchestrator/graph<br/>LangGraph 11 节点]
    TP[TestPlanningService]
    AG[8 个 Agent]
    LLM[integrations/llm<br/>LLMClient/Chain/Prompt]
  end

  subgraph Data
    REPO[data/repositories]
    ENT[data/entities 10 张表]
    DB[(SQLite<br/>reqtestagent.db)]
    CP[(graph_checkpoints.db)]
    FILE[data/requirements, testcases, vector_index]
  end

  V --> H --> M --> R
  R --> D1
  R --> D2
  R --> WS
  R --> G
  R --> TP
  R --> AG
  R --> REPO
  WS --> ENT
  WS --> LLM
  G --> WS
  G --> TP
  G --> LLM
  G --> ENT
  G --> CP
  AG --> LLM
  REPO --> ENT --> DB
  WS --> FILE
```

---

## 2. 前端 → 后端调用总览

```mermaid
graph LR
  Dashboard[DashboardView] --> P[projects]
  Dashboard --> T[testcases/library/stats]
  Dashboard --> L[llm/providers]
  PL[ProjectListView] --> P
  NP[NewProjectView] --> P
  NP --> W[workflow/upload]
  AV[AnalysisView] --> W
  MV[MindMapView] --> W
  MR[MindMapReview] --> WG[workflow/graph]
  TCV[TestCasesView] --> TL[testcases/library]
  TCV --> W
  WC[WorkflowCases] --> WCA[workflow/cases]
  PV[ProviderView] --> L
  SV[SettingsView] --> A[auth]
  TV[TestVerification] --> VF[verification]
  GT[GenerateTest<br/>模拟] --> TL
```

---

## 3. 登录与鉴权链

```mermaid
sequenceDiagram
  participant U as Login.vue
  participant A as /auth/login
  participant S as AuthService
  participant R as UserRepository
  participant DB as users
  participant H as http.ts
  participant M as 中间件
  participant RT as 业务路由

  U->>A: username/password（原生 fetch）
  A->>S: authenticate
  S->>R: find_by_username
  R->>DB: SELECT
  S-->>A: user + token = user_id.uuid
  A-->>U: token
  U->>H: 存 localStorage
  H->>M: Authorization: Bearer token
  M->>M: 仅检查前缀（不验签）
  M->>RT: 放行
  RT->>S: verify_token → 切分取 user_id 查库
  Note over S: 无签名、无过期 → token 可伪造
```

---

## 4. 项目管理链

```mermaid
sequenceDiagram
  participant V as ProjectListView
  participant API as /projects
  participant R as ProjectRepository
  participant DB as projects
  participant X as RequirementModel/TestCaseEntity

  V->>API: GET /projects（user_id 依赖）
  API->>R: find_by_user(user_id)
  R->>DB: SELECT
  V->>API: GET /projects/stats
  API->>X: 直查 requirements / test_cases（user_id + project_id）
  V->>API: DELETE /projects/{id}
  API->>R: delete(project.id)
  Note over API: 关联需求/用例保留，且无外键
```

---

## 5. 上传与解析链

```mermaid
sequenceDiagram
  participant V as NewProjectView/AnalysisView
  participant API as /workflow/upload
  participant WS as WorkflowService
  participant P as utils/document_parser
  participant LLM as LLMClient(_llm_for user_id)
  participant DB as workflow_analyses

  V->>API: multipart 文件
  API->>API: get_user_id()（未验签）
  API->>WS: ingest_file/ingest_text
  WS->>P: PDF/Word/Markdown 解析 或 图片→LLM 视觉
  WS->>LLM: 测试点抽取
  WS->>DB: _persist_analysis（test_points JSON）
  API-->>V: analysis_id + 测试点
```

---

## 6. 脑图生成 / 保存 / 版本链

```mermaid
sequenceDiagram
  participant V as MindMapView
  participant API as /workflow
  participant WS as WorkflowService
  participant LLM as LLMClient
  participant MM as workflow_mind_maps
  participant VER as mindmap_versions

  V->>API: POST /analyze/{id}/mindmap
  API->>WS: build_mindmap(analysis_id, user_id)
  WS->>LLM: _build_mindmap_from_llm
  WS->>WS: _normalize_tree（补 node_id/level/order）
  WS->>MM: upsert map_data
  V->>API: GET /mindmap/{id}
  API-->>V: 业务树 → simple-mind-map
  V->>API: PUT /mindmap（1500ms 防抖）
  API->>WS: save_mindmap(analysis_id, map, structure, summary)
  WS->>MM: 更新当前
  WS->>VER: _create_mindmap_version（version_no/summary）
  Note over V: data 同时作为 map_data 与 structure（快照失真）
```

---

## 7. LangGraph 确认工作流

```mermaid
graph TB
  START([start]) --> P1[parse_sources]
  P1 --> P2[analyze_requirements<br/>仅数据转换]
  P2 --> P3[generate_test_points<br/>LLM 脑图]
  P3 --> P4[human_review_interrupt<br/>interrupt + checkpointer]
  P4 -->|confirm| P5[normalize_mindmap<br/>确认版落库]
  P4 -->|edit 且校验失败| END1([END needs_user_input])
  P5 --> P5b[analyze_function_hierarchy<br/>功能层级分析]
  P5b --> P6[plan_test_coverage<br/>规则引擎]
  P6 --> P7[generate_cases_by_subfunction<br/>分批 LLM]
  P7 --> P8[validate_cases<br/>6 项校验]
  P8 -->|有缺失且轮次<1| P9[repair_missing_cases]
  P9 --> P8
  P8 -->|完成| P10[persist_results<br/>workflow_test_cases]
  P10 --> END2([END completed])
```

---

## 8. 用例生成与查询链（双库断链）

```mermaid
graph LR
  subgraph AI 生成
    A1[/workflow/analyze/{id}/testcases/] --> S1[WorkflowService.generate_testcases]
    S1 --> E1[(workflow_test_cases)]
    A2[/workflow/graph/{task}/confirm] --> S2[LangGraph persist_results]
    S2 --> E1
  end
  subgraph 页面管理
    A3[/testcases/library/] --> S3[TestCaseRepository]
    S3 --> E2[(test_cases)]
    A3b[/testcases/library/{id}/] --> S3
  end
  E1 -. 前端 batchCreateLibrary 一次性复制<br/>V2 字段丢失 .-> E2
  subgraph 隐藏入口
    A4[/workflow/cases/] --> S4[workflow_cases.py]
    S4 --> E1
  end
```

---

## 9. LLM Provider 调用链

```mermaid
graph LR
  PV[ProviderView] --> API[/llm/providers CRUD + test/]
  API --> S[LLMProviderService]
  S --> ENC[Fernet 加密/掩码]
  ENC --> E[(llm_provider_configs)]
  API --> PROBE[_probe base_url<br/>SSRF 风险]
  S --> RES[LLMConfigResolver]
  RES --> C[get_llm_client user_id]
  C --> WS[WorkflowService ✅]
  C --> G[LangGraph ❌ 未传 user_id]
  C --> AG[Agents ❌ 无 user_id]
```

---

## 10. 数据库实体关系（实际无 FK）

```mermaid
erDiagram
  USERS ||..o{ PROJECTS : "user_id 逻辑关联"
  USERS ||..o{ REQUIREMENTS : "user_id 逻辑关联"
  PROJECTS ||..o{ REQUIREMENTS : "project_id 逻辑关联"
  REQUIREMENTS ||..o{ WORKFLOW_ANALYSES : "req_id 逻辑关联"
  WORKFLOW_ANALYSES ||..o{ WORKFLOW_MIND_MAPS : "analysis_id"
  WORKFLOW_ANALYSES ||..o{ MINDMAP_VERSIONS : "analysis_id"
  WORKFLOW_ANALYSES ||..o{ WORKFLOW_TEST_CASES : "analysis_id"
  WORKFLOW_MIND_MAPS ||..o{ WORKFLOW_TEST_CASES : "current_version_id"
  PROJECTS ||..o{ TEST_CASES : "project_id"

  TEST_SUITES ||--o{ TEST_CASE_SUITES : "suite_id (FK)"
  TEST_CASES ||--o{ TEST_CASE_SUITES : "test_id (FK)"
  TEST_RUNS ||--o{ TEST_CASE_EXECUTIONS : "run_id (FK)"
  TEST_CASES ||--o{ TEST_CASE_EXECUTIONS : "test_id (FK)"
  TEST_CASES ||--o{ TEST_CASE_AUDITS : "test_id (FK)"
```

说明：
- `||..o{` 表示**逻辑关联、无数据库外键**；`||--o{` 表示真实 FK（仅存在于旧用例套件体系）。
- 旧表 `test_cases` 与 V2 表 `workflow_test_cases` 之间**没有任何关系**。

---

## 11. 工作流入口对照（现存两套）

| 入口 | Router | 实现 | 前端 |
|---|---|---|---|
| `/api/v1/workflow/*` | `api/routes/workflow.py` | `WorkflowService`（直接 LLM） | AnalysisView / MindMapView / TestCasesView |
| `/api/v1/workflow/graph/*` | `api/routes/workflow_graph.py` | `orchestrator/graph`（LangGraph） | MindMapReview（隐藏） |

已下线（2026-11 清理，勿再引用）：
- `/api/v1/workflows/*` → `MainOrchestrator`（文件已删除，`api/main.py` 已移除注册）
- `core/state_graph.py`（自研图执行，文件已删除）
