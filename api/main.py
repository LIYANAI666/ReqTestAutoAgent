"""
FastAPI应用入口
"""
from contextlib import asynccontextmanager
from datetime import datetime

import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from api.models import HealthCheckResponse
from utils.logger import get_logger
from api.routes import requirement, bug, auth
from api.routes import testcases
from api.routes import project, verification
from api.routes import workflow as linear_workflow
from api.routes import workflow_graph
from api.routes import workflow_cases
from api.routes import llm
from api.routes import notification
from api.routes import demo
from api.routes import versions
from api.routes import automation

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    
    在应用启动时初始化资源，关闭时清理资源
    """
    # 启动时
    logger.info("应用启动中...")

    # 安全校验：生产环境必须使用强随机 SECRET_KEY，否则拒绝启动
    from config.settings import (
        DEFAULT_SECRET_KEYS,
        ensure_secure_secret_key,
        settings as app_settings,
    )
    if app_settings.SECRET_KEY.strip() in DEFAULT_SECRET_KEYS:
        logger.warning(
            "SECRET_KEY 仍为默认值，生产环境必须通过环境变量覆盖，否则登录令牌可被伪造"
        )
    ensure_secure_secret_key(app_settings)
    
    try:
        # 初始化数据库：统一走 Alembic 迁移，不再使用 create_all
        from data import get_database
        from data.schema import upgrade_database
        if app_settings.AUTO_MIGRATE_ON_STARTUP:
            db = get_database()
            upgrade_database(str(db.engine.url))
            logger.info("数据库迁移检查完成")
        else:
            logger.info(
                "已跳过启动迁移（AUTO_MIGRATE_ON_STARTUP=false），"
                "请确保发布流程已执行 alembic upgrade head"
            )
        
        # 初始化向量存储
        from integrations.vector_store import init_default_collections
        try:
            init_default_collections()
            logger.info("向量存储初始化成功")
        except Exception as e:
            logger.warning(f"向量存储初始化失败: {str(e)}")
        
        logger.info("应用启动完成")
        
    except Exception as e:
        logger.error(f"应用启动失败: {str(e)}")
    
    yield
    
    # 关闭时
    logger.info("应用关闭中...")
    logger.info("应用关闭完成")


# 创建FastAPI应用
app = FastAPI(
    title="需求驱动的测试用例智能生成Agent",
    description="""
## 项目介绍

这是一个基于AI的测试用例智能生成系统，主要功能：

- **需求解析**：自动解析PRD和需求文档
- **用例生成**：基于等价类、边界值等方法自动生成测试用例
- **BUG关联**：关联历史BUG，补充异常场景
- **向量搜索**：基于语义相似度搜索历史用例和BUG

## 技术栈

- **框架**: FastAPI + SQLAlchemy
- **AI**: LangChain + OpenAI GPT
- **向量数据库**: FAISS
- **测试框架**: pytest
    """,
    version="1.0.0",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:5173",
        "http://localhost:5174",
        # 生产环境
        "http://223.4.179.237:8080",
        "http://223.4.179.237:8000",
        "http://223.4.179.237",
        "https://reqtest.pro",
        "https://www.reqtest.pro",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 全局Token校验中间件 - 保护所有 /api/v1/ 接口（除认证相关外）
@app.middleware("http")
async def auth_token_middleware(request: Request, call_next):
    # 当前请求绑定的 LLM 用户上下文 token（用于请求结束后恢复）
    llm_ctx_token = None
    # 无需token验证的路径列表
    public_paths = [
        "/api/v1/auth/login",
        "/api/v1/auth/login/phone",
        "/api/v1/auth/login/email",
        "/api/v1/auth/guest",
        "/api/v1/auth/register",
        "/api/v1/auth/register/email",
        "/api/v1/auth/send-sms-code",
        "/api/v1/auth/send-email-code",
        "/api/v1/auth/captcha/image",
        "/health",
        "/api/info",
        "/",
        "/docs",
        "/redoc",
        "/openapi.json",
    ]
    
    # 检查当前路径是否需要token验证（预检请求放行）
    if request.url.path.startswith("/api/v1/") and request.method != "OPTIONS":
        # 检查是否是公开路径
        is_public = any(
            request.url.path == p or request.url.path.startswith(p + "/")
            for p in public_paths
        )
        
        if not is_public:
            # 验证Authorization头
            auth_header = request.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                return JSONResponse(
                    status_code=401,
                    content={
                        "success": False,
                        "message": "未携带有效登录令牌，请先登录",
                        "detail": "缺少Bearer token"
                    }
                )

            # 校验令牌签名与有效期，防止伪造/过期令牌进入业务层
            from services.auth_service import decode_access_token

            token = auth_header[7:].strip()
            payload = decode_access_token(token)
            if not payload:
                return JSONResponse(
                    status_code=401,
                    content={
                        "success": False,
                        "message": "登录令牌无效或已过期，请重新登录",
                        "detail": "invalid or expired token"
                    }
                )
            request.state.user_id = payload["uid"]

            # 绑定用户模型上下文：请求内创建的 Agent 自动使用该用户的模型配置
            from integrations.llm.langchain_client import set_llm_user_context

            llm_ctx_token = set_llm_user_context(payload["uid"])

    try:
        response = await call_next(request)
    finally:
        if llm_ctx_token is not None:
            from integrations.llm.langchain_client import reset_llm_user_context

            reset_llm_user_context(llm_ctx_token)
    return response


# 全局异常处理
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理 - 记录详细错误日志"""
    import traceback
    tb = traceback.format_exc()
    logger.error(f"全局异常 [{type(exc).__name__}]: {str(exc)}\n路径: {request.method} {request.url.path}\n{tb}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "内部服务器错误，请稍后重试",
            "detail": str(exc) if app.debug else None
        }
    )


# ==================== 前端静态文件服务 ====================

FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")

# 挂载静态资源（JS/CSS/图片），路径为 /assets/
if os.path.isdir(os.path.join(FRONTEND_DIST, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="assets")


# 注册路由

app.include_router(auth.router, prefix="/api/v1")
app.include_router(requirement.router, prefix="/api/v1")
app.include_router(testcases.router, prefix="/api/v1")
app.include_router(project.router, prefix="/api/v1")
app.include_router(bug.router, prefix="/api/v1")
app.include_router(verification.router, prefix="/api/v1")
app.include_router(linear_workflow.router)
app.include_router(workflow_graph.router)
app.include_router(workflow_cases.router)
app.include_router(llm.router, prefix="/api/v1")
app.include_router(notification.router)
app.include_router(demo.router)
app.include_router(versions.router, prefix="/api/v1")
app.include_router(automation.router, prefix="/api/v1")


# 健康检查
@app.get("/health", response_model=HealthCheckResponse, tags=["系统"])
async def health_check():
    """
    健康检查 - 第3轮优化增强
    
    检查系统各组件状态：
    - 数据库连接（MySQL/SQLite）
    - 缓存连接（Redis）
    - 向量存储（FAISS/ChromaDB）
    - LLM API可用性
    """
    db_status = "healthy"
    cache_status = "healthy"
    vector_status = "healthy"
    llm_status = "healthy"
    
    # 数据库检查
    try:
        from data import get_database
        from sqlalchemy import text
        db = get_database()
        with db.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"
    
    # 缓存检查（Redis - 保持不变）
    try:
        from config.settings import settings
        import redis
        if settings.CACHE_ENABLED:
            r = redis.from_url(settings.REDIS_URL, socket_connect_timeout=2)
            r.ping()
            r.close()
        else:
            cache_status = "disabled"
    except Exception as e:
        cache_status = f"unhealthy: {str(e)}"
    
    # 向量存储检查
    try:
        from integrations.vector_store import get_vector_store_manager
        manager = get_vector_store_manager()
        manager.list_collections()
    except Exception as e:
        vector_status = f"unhealthy: {str(e)}"
    
    # LLM API检查
    try:
        from config.settings import settings
        if settings.LLM_API_KEY:
            from integrations.llm.langchain_client import get_llm_client
            client = get_llm_client()
            client.get_token_count("health check")
        else:
            llm_status = "not_configured"
    except Exception as e:
        llm_status = f"unhealthy: {str(e)}"
    
    # 综合状态
    components = [db_status, cache_status, vector_status, llm_status]
    healthy_count = sum(1 for c in components if c == "healthy" or c == "disabled" or c == "not_configured")
    overall_status = "healthy" if healthy_count == 4 else "degraded" if healthy_count >= 2 else "unhealthy"
    
    return HealthCheckResponse(
        status=overall_status,
        version="1.0.0",
        database=db_status,
        cache=cache_status,
        vector_store=vector_status,
        llm=llm_status,
        timestamp=datetime.now()
    )


# 根路径 - 返回前端页面
@app.get("/", tags=["系统"])
async def root():
    """返回前端 SPA 页面"""
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if os.path.isfile(index_path):
        return HTMLResponse(open(index_path, encoding="utf-8").read())
    return {
        "name": "需求驱动的测试用例智能生成Agent",
        "version": "1.0.0",
        "docs_url": "/docs",
        "redoc_url": "/redoc"
    }


# API文档信息
@app.get("/api/info", tags=["系统"])
async def api_info():
    """
    API信息
    
    返回API的路由信息
    """
    routes = []
    for route in app.routes:
        if hasattr(route, "path") and hasattr(route, "methods"):
            routes.append({
                "path": route.path,
                "methods": list(route.methods - {"HEAD", "OPTIONS"}) if route.methods else []
            })
    
    return {
        "version": "1.0.0",
        "total_routes": len(routes),
        "routes": routes
    }


# ==================== SPA 前端路由（必须在最后） ====================

@app.get("/{full_path:path}", tags=["前端"])
async def serve_frontend(full_path: str):
    """SPA 前端路由 - 所有非 API 路径返回 index.html"""
    # 跳过 API/Docs/Health 路径
    if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("openapi") or full_path == "health":
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if os.path.isfile(index_path):
        return HTMLResponse(open(index_path, encoding="utf-8").read())
    return JSONResponse({"detail": "Frontend not built"}, status_code=503)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )