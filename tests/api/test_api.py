"""
API测试
测试FastAPI接口
"""
import pytest
from fastapi.testclient import TestClient

from api.main import app
from services.auth_service import create_access_token
from tests.llm_probe import probe_llm

client = TestClient(app)
# 全局Token中间件只校验 Bearer 前缀，默认带上认证头避免 401
client.headers.update(
    {"Authorization": f"Bearer {create_access_token('test-user-001')}"}
)


@pytest.fixture(autouse=True)
def _override_auth_dependencies():
    """绕过真实 Token 校验，固定返回测试用户（与 conftest 中的 mock 保持一致）"""
    from api.dependencies import get_current_user_id, get_current_user

    app.dependency_overrides[get_current_user_id] = lambda: "test-user-001"
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": "test-user-001",
        "username": "testuser",
    }
    yield


class TestWorkflowGraphAPI:
    """LangGraph 人工审核工作流API测试（旧 /workflows 编排器已下线）"""

    def test_start_requires_requirement(self):
        """测试启动工作流时需求文本与文件路径同时为空"""
        response = client.post("/api/v1/workflow/graph/start", json={})

        assert response.status_code == 400

    def test_get_unknown_task_returns_404(self):
        """测试查询不存在的任务"""
        response = client.get("/api/v1/workflow/graph/NOT-EXIST-TASK")

        assert response.status_code == 404

    def test_cancel_unknown_task_returns_404(self):
        """测试取消不存在的任务"""
        response = client.post("/api/v1/workflow/graph/NOT-EXIST-TASK/cancel")

        assert response.status_code == 404

    def test_start_graph_workflow_with_text(self):
        """测试以文本启动工作流并进入脑图审核

        需要真实可用的 LLM（含余额）。用真实探活判断，余额耗尽时跳过而不是
        把计费问题报成代码失败。
        """
        usable, reason = probe_llm()
        if not usable:
            pytest.skip(reason)

        response = client.post(
            "/api/v1/workflow/graph/start",
            json={"requirement_text": "用户登录功能：用户名3-20字符，密码6-16字符"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data.get("task_id")
        assert data.get("status") in ("awaiting_mindmap_review", "needs_user_input")


class TestRequirementAPI:
    """需求API测试"""

    def test_create_requirement(self):
        """测试创建需求"""
        response = client.post(
            "/api/v1/requirements/",
            json={
                "title": "测试需求",
                "description": "测试描述",
                "content": "测试内容",
                "module": "测试模块",
                "project_id": "proj-test"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "requirement_id" in data["data"]

    def test_get_requirement(self):
        """测试获取需求"""
        # 先创建需求
        create_response = client.post(
            "/api/v1/requirements/",
            json={
                "title": "测试需求",
                "description": "测试描述",
                "content": "测试内容",
                "module": "测试模块",
                "project_id": "proj-test"
            }
        )
        
        requirement_id = create_response.json()["data"]["requirement_id"]
        
        # 然后获取需求
        response = client.get(f"/api/v1/requirements/{requirement_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["requirement_id"] == requirement_id

    def test_update_requirement(self):
        """测试更新需求"""
        # 先创建需求
        create_response = client.post(
            "/api/v1/requirements/",
            json={
                "title": "原始标题",
                "description": "测试描述",
                "content": "测试内容",
                "module": "测试模块",
                "project_id": "proj-test"
            }
        )
        
        requirement_id = create_response.json()["data"]["requirement_id"]
        
        # 然后更新需求
        response = client.put(
            f"/api/v1/requirements/{requirement_id}",
            json={
                "title": "更新后的标题",
                "description": "更新后的描述"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        # 更新接口只返回成功标识，需重新查询确认字段已生效
        detail = client.get(f"/api/v1/requirements/{requirement_id}").json()
        assert detail["data"]["title"] == "更新后的标题"

    def test_delete_requirement(self):
        """测试删除需求"""
        # 先创建需求
        create_response = client.post(
            "/api/v1/requirements/",
            json={
                "title": "待删除需求",
                "description": "测试描述",
                "content": "测试内容",
                "module": "测试模块",
                "project_id": "proj-test"
            }
        )
        
        requirement_id = create_response.json()["data"]["requirement_id"]
        
        # 然后删除需求
        response = client.delete(f"/api/v1/requirements/{requirement_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


class TestTestCaseAPI:
    """测试用例API测试"""

    def test_create_test_case(self):
        """测试创建测试用例"""
        response = client.post(
            "/api/v1/testcases/",
            json={
                "title": "测试用例",
                "description": "测试描述",
                "test_type": "UI测试",
                "module": "测试模块",
                "requirement_id": "REQ-TEST001",
                "project_id": "proj-test",
                "test_method": "等价类划分",
                "priority": "P1",
                "preconditions": ["前置条件"],
                "steps": ["1. 操作1", "2. 预期：结果1"],
                "expected_result": "预期结果"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "test_id" in data
        assert "id" in data

    def test_get_test_case(self):
        """测试获取测试用例"""
        # 先创建测试用例
        create_response = client.post(
            "/api/v1/testcases/",
            json={
                "title": "测试用例",
                "description": "测试描述",
                "test_type": "UI测试",
                "module": "测试模块",
                "requirement_id": "REQ-TEST001",
                "project_id": "proj-test",
                "test_method": "等价类划分",
                "priority": "P1",
                "preconditions": [],
                "steps": [],
                "expected_result": "预期结果"
            }
        )
        
        created = create_response.json()
        test_id = created["test_id"]
        case_id = created["id"]
        
        # 然后按数据库主键获取测试用例
        response = client.get(f"/api/v1/testcases/{case_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["test_id"] == test_id

    def test_list_test_cases(self):
        """测试获取测试用例列表"""
        response = client.get("/api/v1/testcases/")

        assert response.status_code == 200
        assert isinstance(response.json(), list)


class TestBugAPI:
    """BUG API测试"""

    def test_create_bug(self):
        """测试创建BUG"""
        response = client.post(
            "/api/v1/bugs/",
            json={
                "title": "测试BUG",
                "description": "BUG描述",
                "module": "测试模块",
                "bug_type": "功能缺陷",
                "severity": "HIGH",
                "status": "NEW",
                "reproduction_steps": ["步骤1", "步骤2"]
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "bug_id" in data["data"]

    def test_get_bug(self):
        """测试获取BUG"""
        # 先创建BUG
        create_response = client.post(
            "/api/v1/bugs/",
            json={
                "title": "测试BUG",
                "description": "BUG描述",
                "module": "测试模块",
                "bug_type": "功能缺陷",
                "severity": "HIGH",
                "status": "NEW",
                "reproduction_steps": ["步骤1", "步骤2"]
            }
        )
        
        bug_id = create_response.json()["data"]["bug_id"]
        
        # 然后获取BUG
        response = client.get(f"/api/v1/bugs/{bug_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["bug_id"] == bug_id