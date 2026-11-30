# ReqTestAutoAgent 项目结构说明

## 项目目录结构

```
ReqTestAutoAgent/
├── backend/                    # 后端服务 (FastAPI)
│   ├── api/                   # API路由层
│   │   ├── routes/           # 各模块路由
│   │   ├── deps.py           # 依赖注入
│   │   ├── main.py           # FastAPI应用入口
│   │   └── models.py         # 请求/响应模型
│   ├── services/              # 业务逻辑层
│   │   ├── auth_service.py   # 认证服务
│   │   ├── requirement_service.py
│   │   ├── testcase_service.py
│   │   └── ...
│   ├── data/                  # 数据访问层
│   │   ├── entities/         # 数据库实体
│   │   ├── repositories/     # 数据仓库
│   │   └── database.py       # 数据库配置
│   ├── core/                  # 核心模型
│   │   └── models/           # 业务模型
│   ├── config/                # 配置管理
│   │   ├── settings.py       # 应用配置
│   │   ├── prompts.yaml      # Agent提示词配置
│   │   └── logging.yaml      # 日志配置
│   └── utils/                 # 后端工具
│       ├── validators.py     # 验证器
│       ├── redis_cache.py    # Redis缓存
│       └── logger.py         # 日志工具
│
├── frontend/                   # 前端应用 (Vue 3 + TypeScript)
│   ├── src/
│   │   ├── api/              # API调用
│   │   ├── views/            # 页面组件
│   │   ├── stores/           # 状态管理(Pinia)
│   │   ├── router/           # 路由配置
│   │   ├── utils/            # 前端工具
│   │   └── types/            # TypeScript类型
│   ├── dist/                  # 构建产物
│   ├── package.json
│   └── vite.config.ts
│
├── agents/                     # AI Agent模块
│   ├── base/                  # Agent基类
│   ├── requirement/           # 需求解析Agent
│   ├── testcase/              # 测试用例生成Agent
│   ├── bug/                   # Bug关联分析Agent
│   ├── change/                # 变更检测Agent
│   └── ui/                    # UI测试生成Agent
│
├── orchestrator/               # 工作流编排（LangGraph 人工审核）
│   └── graph/                 # 图定义、节点与工作流服务
│       ├── graph.py
│       ├── nodes.py
│       ├── service.py
│       └── state.py
│
├── integrations/               # 外部系统集成
│   ├── llm/                   # LLM集成(LangChain)
│   │   ├── langchain_client.py
│   │   ├── chains.py
│   │   └── prompts.py
│   └── vector_store/          # 向量存储(FAISS)
│       ├── faiss_store.py
│       └── chroma_store.py
│
├── tests/                      # 测试代码
│   ├── unit/                  # 单元测试
│   ├── integration/           # 集成测试
│   └── agents/                # Agent测试
│
├── scripts/                    # 工具脚本
│   ├── init_users.py          # 初始化用户
│   ├── test_redis.py          # Redis测试
│   └── test_validators.py     # 验证器测试
│
├── docs/                       # 项目文档
│   └── REDIS_SETUP.md
│
├── logs/                       # 运行日志
│
├── migrations/                 # 数据库迁移(Alembic)
│
├── .env                        # 环境变量
├── requirements.txt            # Python依赖
├── docker-compose.yml          # Docker编排
└── README.md                   # 项目说明
```

## 技术栈

### 后端 (backend/)
- **框架**: FastAPI
- **数据库**: MySQL + SQLAlchemy
- **缓存**: Redis
- **架构**: 三层架构 (API -> Service -> Repository)

### 前端 (frontend/)
- **框架**: Vue 3 + TypeScript
- **UI库**: Element Plus
- **状态管理**: Pinia
- **构建工具**: Vite

### AI Agent (agents/)
- **框架**: LangChain
- **LLM**: OpenAI / 其他兼容API
- **向量存储**: FAISS

## 快速开始

### 1. 启动后端
```bash
cd backend
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. 启动前端
```bash
cd frontend
npm install
npm run dev
```

### 3. 初始化数据库
```bash
python scripts/init_users.py
```

## 模块说明

| 模块 | 说明 | 技术栈 |
|------|------|--------|
| backend/ | 后端API服务 | FastAPI + MySQL + Redis |
| frontend/ | 前端Web应用 | Vue 3 + TypeScript |
| agents/ | AI智能体 | LangChain + LLM |
| integrations/ | 外部集成 | FAISS + LangChain |

## 开发指南

### 后端开发
1. 在 `backend/api/routes/` 添加API路由
2. 在 `backend/services/` 实现业务逻辑
3. 在 `backend/data/repositories/` 实现数据访问
4. 在 `backend/data/entities/` 定义数据库实体

### 前端开发
1. 在 `frontend/src/views/` 添加页面组件
2. 在 `frontend/src/api/` 添加API调用
3. 在 `frontend/src/stores/` 添加状态管理

### Agent开发
1. 在 `agents/base/` 继承BaseAgent创建新Agent
2. 在 `agents/对应模块/` 实现具体Agent逻辑
3. 在 `agents/orchestrator/` 编排多个Agent协作
