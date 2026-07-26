# 数据库存储与测试验证系统 — 实现方案

## Context
当前系统已具备用户认证、测试用例管理的基础功能，但存在以下不足：
1. 用户信息编辑是"即时保存"模式（PUT /auth/me 直接写库），无法区分"临时编辑"和"确认保存"
2. 测试用例虽有审计表，但缺少显式的"草稿→保存"工作流
3. 缺少系统化的功能测试验证流程和测试报告

本方案在现有功能基础上进行升级改造，核心思路是引入**草稿表（Draft）**实现"编辑中"与"已保存"的状态分离。

## 架构设计

```
┌─────────────────────────────────────────────────────┐
│                    前端 (Vue 3)                       │
│  ┌──────────┐  ┌───────────┐  ┌──────────────────┐  │
│  │ 用户设置页 │  │ 测试用例页  │  │ 测试验证面板      │  │
│  │ (草稿编辑) │  │ (草稿+保存) │  │ (3轮测试报告)    │  │
│  └─────┬────┘  └─────┬─────┘  └────────┬─────────┘  │
│        │             │                  │            │
│  ┌─────┴─────┐ ┌─────┴─────┐  ┌────────┴─────────┐  │
│  │ draftStore │ │ testcase   │  │ verificationStore│  │
│  │  (Pinia)   │ │ DraftStore │  │    (Pinia)       │  │
│  └─────┬─────┘ └─────┬─────┘  └────────┬─────────┘  │
└────────┼─────────────┼─────────────────┼────────────┘
         │             │                 │
         ▼             ▼                 ▼
┌─────────────────────────────────────────────────────┐
│                  后端 API (FastAPI)                    │
│  /api/v1/auth/me/draft    /api/v1/testcases/draft    │
│  /api/v1/auth/me/draft/save                          │
│  /api/v1/verification/run                            │
└──────────────────────┬──────────────────────────────┘
                       │
         ┌─────────────┼─────────────┐
         ▼             ▼             ▼
    ┌─────────┐  ┌──────────┐  ┌──────────────┐
    │ SQLite  │  │  Redis   │  │ 测试脚本引擎  │
    │ (草稿表) │  │ (缓存)   │  │ (pytest)     │
    └─────────┘  └──────────┘  └──────────────┘
```

## 实施步骤

### 步骤 1：新增数据库实体 — 用户草稿表
**文件**: `data/entities/user_entity.py`（追加）

新增 `UserProfileDraftEntity`：
- `id`: 主键
- `user_id`: 用户ID（唯一索引，每个用户仅一条草稿）
- `draft_data`: JSON字段，存储临时编辑的所有字段
- `created_at` / `updated_at`: 时间戳

### 步骤 2：新增数据库实体 — 测试用例草稿表
**文件**: `data/entities/testcase_entity.py`（追加）

新增 `TestCaseDraftEntity`：
- `id`: 主键
- `draft_id`: 草稿唯一标识
- `test_id`: 关联的测试用例ID（可为空，表示新建）
- `user_id`: 用户隔离
- `draft_data`: JSON字段，存储测试用例草稿数据
- `status`: draft / saved
- `created_at` / `updated_at`

### 步骤 3：新增数据库实体 — 测试验证记录表
**文件**: `data/entities/testcase_entity.py`（追加）

新增 `TestVerificationRecord`：
- `id`: 主键
- `record_id`: 唯一标识（VR-001）
- `round`: 测试轮次（1/2/3）
- `test_category`: 测试类别（login/database/cache/recall）
- `test_name`: 测试名称
- `expected_result`: 期望结果
- `actual_result`: 实际结果
- `status`: pass/fail/blocked
- `issues_found`: 发现的问题
- `fix_description`: 修复方案
- `executed_at`: 执行时间
- `user_id`: 用户隔离

### 步骤 4：后端 — 用户草稿服务
**文件**: `services/user_draft_service.py`（新建）

- `save_draft(user_id, draft_data)`: 保存用户信息草稿
- `get_draft(user_id)`: 获取草稿
- `commit_draft(user_id)`: 将草稿提交到UserEntity（持久化）
- `discard_draft(user_id)`: 丢弃草稿
- 提交时同步更新Redis缓存

### 步骤 5：后端 — 用户草稿API路由
**文件**: `api/routes/auth.py`（追加路由）

新增端点：
- `PUT /auth/me/draft` — 保存用户信息草稿（不持久化到UserEntity）
- `GET /auth/me/draft` — 获取当前草稿
- `POST /auth/me/draft/save` — 确认保存：将草稿写入UserEntity + 更新Redis
- `DELETE /auth/me/draft` — 丢弃草稿

### 步骤 6：后端 — 测试用例草稿服务与API
**文件**: `services/testcase_draft_service.py`（新建）
**文件**: `api/routes/testcases.py`（追加路由）

- `POST /api/v1/testcases/draft` — 保存测试用例草稿
- `GET /api/v1/testcases/draft` — 获取用户所有草稿
- `POST /api/v1/testcases/draft/{draft_id}/save` — 确认保存草稿→正式用例
- `DELETE /api/v1/testcases/draft/{draft_id}` — 删除草稿
- 保存时自动创建TestCaseAuditEntity审计记录

### 步骤 7：后端 — 测试验证服务
**文件**: `services/verification_service.py`（新建）

- `run_verification_round(round_num)`: 执行一轮测试验证
- `generate_test_report()`: 生成测试报告
- `create_test_accounts()`: 创建符合约束的测试账号

核心验证项：
1. 用户信息保存→数据库更新→Redis缓存同步→下次登录回显
2. 测试用例保存→下次登录准确回显
3. 未保存草稿→不持久化→不影响下次登录
4. 账号字段约束验证

### 步骤 8：前端 — 用户设置页面改造
**文件**: `frontend/src/views/settings/Profile.vue`（新建或改造）

- 从后端加载草稿（如果有）或当前用户信息
- 编辑字段：nickname, real_name, department, email, phone, bio
- 提供"保存"和"取消"按钮
- "保存"→调用POST /auth/me/draft/save，持久化
- "取消"→调用DELETE /auth/me/draft，丢弃草稿，恢复原值
- 编辑过程中自动保存草稿（防丢失）

### 步骤 9：前端 — 草稿状态管理Store
**文件**: `frontend/src/stores/userDraftStore.ts`（新建）

- 管理用户草稿的加载、自动保存、提交、丢弃
- 与后端草稿API同步

### 步骤 10：前端 — 测试验证面板
**文件**: `frontend/src/views/verification/TestVerification.vue`（新建）

- 展示3轮测试结果
- 显示测试用例执行状态
- 测试报告导出

### 步骤 11：执行3轮测试验证
**文件**: `tests/verification/`（新建测试脚本）

每轮测试流程：
1. 执行测试脚本
2. 记录测试结果到TestVerificationRecord表
3. 分析失败项，修复问题
4. 生成测试报告

## 验证方法

### 端到端验证流程
1. 启动后端 `uvicorn api.main:app --host 0.0.0.0 --port 8000`
2. 启动前端 `npm run dev`（在 frontend 目录）
3. 注册新用户 → 登录 → 编辑个人信息（不保存）→ 登出 → 重新登录 → 验证信息未改变
4. 编辑个人信息 → 点击保存 → 登出 → 重新登录 → 验证信息已更新
5. 创建测试用例草稿 → 不保存 → 刷新页面 → 验证草稿丢失
6. 创建测试用例 → 保存 → 登出 → 重新登录 → 验证用例回显正确
7. 运行测试脚本 → 查看测试报告

### 关键文件清单
| 类型 | 文件 | 操作 |
|------|------|------|
| 实体 | `data/entities/user_entity.py` | 追加 UserProfileDraftEntity |
| 实体 | `data/entities/testcase_entity.py` | 追加 TestCaseDraftEntity, TestVerificationRecord |
| 服务 | `services/user_draft_service.py` | 新建 |
| 服务 | `services/testcase_draft_service.py` | 新建 |
| 服务 | `services/verification_service.py` | 新建 |
| API | `api/routes/auth.py` | 追加 4 个草稿端点 |
| API | `api/routes/testcases.py` | 追加 4 个草稿端点 |
| Store | `frontend/src/stores/userDraftStore.ts` | 新建 |
| 页面 | `frontend/src/views/settings/Profile.vue` | 新建/改造 |
| 页面 | `frontend/src/views/verification/TestVerification.vue` | 新建 |
| 测试 | `tests/verification/` | 新建测试脚本 |