"""
API测试模块的pytest配置
提供测试所需的公共fixtures和mock配置
"""
import pytest
import os
import sys

# 必须在导入app之前设置环境变量，避免连接到MySQL
os.environ["DATABASE_URL"] = "sqlite:///test_api.db"

# Mock user authentication for testing
MOCK_USER_ID = "test-user-001"
MOCK_USER_DATA = {"user_id": MOCK_USER_ID, "username": "testuser"}


def mock_get_current_user_id():
    return MOCK_USER_ID


def mock_get_current_user():
    return MOCK_USER_DATA


@pytest.fixture(scope="session")
def test_app():
    """创建测试用的FastAPI应用实例并设置依赖覆盖"""
    from fastapi.testclient import TestClient
    from api.main import app
    from api.dependencies import get_current_user_id, get_current_user

    app.dependency_overrides[get_current_user_id] = mock_get_current_user_id
    app.dependency_overrides[get_current_user] = mock_get_current_user

    return app


@pytest.fixture(scope="session")
def client(test_app):
    """创建测试客户端（带真实签名的认证头，通过全局Token中间件）"""
    from fastapi.testclient import TestClient
    from services.auth_service import create_access_token

    token = create_access_token(MOCK_USER_ID)

    class AuthenticatedTestClient(TestClient):
        """自动添加Authorization头的测试客户端"""
        def request(self, method, url, **kwargs):
            headers = kwargs.get("headers")
            if headers is None:
                headers = {}
            if isinstance(headers, (dict,)):
                headers = dict(headers)
                headers.setdefault("Authorization", f"Bearer {token}")
            kwargs["headers"] = headers
            return super().request(method, url, **kwargs)
    
    return AuthenticatedTestClient(test_app)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Setup test database before all tests"""
    import data.entities  # noqa: F401  确保全部 ORM 模型已注册到 metadata
    from data.database import get_database
    db = get_database()
    # 先清理上一次运行可能残留的表结构，避免旧 schema / 旧索引导致
    # "index already exists" 之类的非确定性失败
    db.drop_all()
    db.create_all()
    yield
    # Cleanup
    db_path = os.path.join(os.getcwd(), "test_api.db")
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except OSError:
            # 删除临时库失败不应判定为测试失败：Windows 文件占用、沙箱只读/拦截删除
            # （如 safe-delete 策略）都会抛 OSError。残留文件下次运行前会被 drop_all 覆盖。
            pass


@pytest.fixture(autouse=True)
def clean_test_data(test_app):
    """每个测试函数执行前清理测试数据"""
    from data.database import get_session
    from data.entities.testcase_entity import (
        TestCaseEntity, TestCaseAuditEntity, TestExecutionEntity,
        TestSuiteEntity, TestRunEntity, SuiteCaseRelation
    )
    from sqlalchemy import text

    session = get_session()
    try:
        # 按顺序清理子表再父表，避免外键约束问题
        session.execute(text("DELETE FROM workflow_test_cases"))
        session.execute(text("DELETE FROM workflow_mind_maps"))
        session.execute(text("DELETE FROM mindmap_versions"))
        session.execute(text("DELETE FROM version_assets"))
        session.execute(text("DELETE FROM project_versions"))
        session.execute(text("DELETE FROM test_case_audits"))
        session.execute(text("DELETE FROM test_case_versions"))
        session.execute(text("DELETE FROM user_llm_task_models"))
        session.execute(text("DELETE FROM test_executions"))
        session.execute(text("DELETE FROM suite_case_relations"))
        session.execute(text("DELETE FROM test_runs"))
        session.execute(text("DELETE FROM test_suites"))
        session.execute(text("DELETE FROM automation_cases"))
        session.execute(text("DELETE FROM test_cases"))
        session.commit()
    except Exception as e:
        session.rollback()
        import logging
        logging.getLogger(__name__).warning(f"清理测试数据失败: {e}")
    finally:
        session.close()