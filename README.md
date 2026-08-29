# 需求驱动的测试用例智能生成Agent

> 基于AI的测试用例自动生成系统，解决80%的手动重复劳动

## 项目简介

ReqTestAutoAgent是一个企业级的测试用例智能生成系统，通过AI技术理解需求文档，自动生成符合测试设计方法的测试用例，并关联历史BUG补充异常场景。

### 核心功能

- 📄 **需求文档解析**：支持PDF、Word、Markdown格式的需求文档
- 🤖 **智能用例生成**：基于等价类、边界值、场景法等测试设计方法
- 🔍 **BUG关联分析**：利用FAISS向量检索关联历史BUG
- 🔄 **变更检测**：自动检测需求变更，标记需更新的用例
- 🚀 **自动化同步**：通过GitActions同步到测试平台
- 🔐 **用户认证**：完整的用户登录、权限管理系统
- 💾 **数据持久化**：MySQL数据库 + Redis缓存

## 技术栈

### 后端 (Backend)
| 技术 | 说明 |
|------|------|
| FastAPI | 异步高性能Web框架 |
| SQLite | 关系数据库（WAL模式） |
| SQLAlchemy | ORM框架 |
| Redis | 缓存服务（可选） |
| LangChain | LLM应用框架 |
| FAISS | 向量数据库 |

### 前端 (Frontend)
| 技术 | 说明 |
|------|------|
| Vue 3 | 渐进式JavaScript框架 |
| TypeScript | 类型安全 |
| Element Plus | UI组件库 |
| Pinia | 状态管理 |
| Vite | 构建工具 |

### AI Agent
| 技术 | 说明 |
|------|------|
| LangChain | Agent框架 |
| OpenAI | 大语言模型 |
| FAISS | 语义搜索 |

## 项目结构

```
ReqTestAutoAgent/
│
├── 📁 frontend/              # 前端应用 (Vue 3 + TypeScript)
│   ├── src/
│   │   ├── views/           # 页面组件
│   │   ├── api/             # API调用
│   │   ├── stores/          # 状态管理
│   │   └── router/          # 路由配置
│   └── package.json
│
├── 📁 api/                   # 后端API (FastAPI)
│   ├── routes/              # API路由
│   ├── main.py              # 应用入口
│   └── models.py            # 请求/响应模型
│
├── 📁 services/              # 业务服务层
│   ├── auth_service.py      # 认证服务
│   ├── requirement_service.py
│   └── testcase_service.py
│
├── 📁 data/                  # 数据访问层
│   ├── entities/            # 数据库实体
│   └── repositories/        # 数据仓库
│
├── 📁 agents/                # AI Agent模块
│   ├── requirement/         # 需求解析Agent
│   ├── testcase/            # 测试生成Agent
│   ├── bug/                 # Bug分析Agent
│   └── orchestrator/        # Agent编排器
│
├── 📁 integrations/          # 外部集成
│   ├── llm/                 # LLM集成
│   └── vector_store/        # 向量存储
│
├── 📁 config/                # 配置管理
├── 📁 utils/                 # 工具函数
├── 📁 tests/                 # 测试代码
├── 📁 scripts/               # 工具脚本
└── 📁 docs/                  # 项目文档
```

> 📖 详细结构说明请查看 [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md)

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- MySQL 8.0+
- Redis 6.0+ (可选)

### 安装步骤

1. 克隆项目
```bash
git clone https://github.com/LIYANAI666/ReqTestAutoAgent.git
cd ReqTestAutoAgent
```

2. 安装后端依赖
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

3. 安装前端依赖
```bash
cd frontend
npm install
cd ..
```

4. 配置环境变量
```bash
cp .env.example .env
# 编辑.env文件，配置数据库和Redis连接
```

5. 初始化数据库
```bash
python scripts/init_users.py
```

### 启动服务

#### 启动后端
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 启动前端
```bash
cd frontend
npm run dev
```

### 访问地址

| 服务 | 地址 |
|------|------|
| 生产环境 | http://223.4.179.237:8080 |
| 本地前端 | http://localhost:5173 |
| API文档 | http://localhost:8000/docs |
| 生产API文档 | http://223.4.179.237:8080/docs |

### 默认测试账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| admin | admin123 | 管理员 |
| test | test123 | 测试用户 |
| testverifier | Verify@12345 | 测试验证员 |
| testuser_alpha | Test@123456 | Alpha测试员 |

## 开发指南

### 后端开发
```bash
# 查看 API 文档
open http://localhost:8000/docs

# 运行测试
pytest tests/
```

### 前端开发
```bash
cd frontend
npm run dev      # 开发模式
npm run build    # 构建生产版本
```

### Agent开发
```python
from agents.requirement.requirement_parser_agent import RequirementParserAgent
from agents.test_generator import TestGenerator

# 解析需求文档
parser = RequirementParser()
requirement = parser.parse("data/requirements/raw/user_login.pdf")

# 生成测试用例
generator = TestGenerator()
test_cases = generator.generate(
    requirement=requirement,
    test_methods=["等价类", "边界值"]
)

# 保存测试用例
for tc in test_cases:
    print(f"用例ID: {tc.test_id}")
    print(f"标题: {tc.title}")
    print(f"步骤: {tc.steps}")
```

## API文档

启动服务后访问：http://localhost:8000/docs

### 主要接口

- `POST /api/v1/requirements/parse` - 解析需求文档
- `POST /api/v1/testcases/generate` - 生成测试用例
- `GET /api/v1/testcases/{test_id}` - 获取测试用例
- `POST /api/v1/bugs/search` - 搜索相似BUG

## 测试

```bash
# 运行所有测试
pytest

# 运行单元测试
pytest tests/unit/

# 运行集成测试
pytest tests/integration/

# 生成覆盖率报告
pytest --cov=. --cov-report=html
```

## 贡献指南

欢迎提交Issue和Pull Request！

## 许可证

MIT License

## 联系方式

- 项目地址：https://github.com/LIYANAI666/ReqTestAutoAgent
- 问题反馈：https://github.com/LIYANAI666/ReqTestAutoAgent/issues

## 更新日志

### v1.0.0 (2026-06-08)
- 初始版本发布
- 实现需求解析、用例生成、BUG关联核心功能