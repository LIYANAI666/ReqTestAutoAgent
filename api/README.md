# 后端服务 (Backend)

基于 FastAPI 构建的 RESTful API 服务。

## 目录说明

| 目录 | 说明 |
|------|------|
| api/ | API路由层，处理HTTP请求 |
| services/ | 业务逻辑层，实现核心业务 |
| data/ | 数据访问层，数据库操作 |
| core/ | 核心模型，业务实体定义 |
| config/ | 配置管理，环境变量 |
| utils/ | 工具函数，通用功能 |

## 架构设计

采用三层架构：
```
API层 (api/) -> 服务层 (services/) -> 数据层 (data/)
```

## 快速启动

```bash
# 启动开发服务器
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# 启动生产服务器
uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API文档

启动服务后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
