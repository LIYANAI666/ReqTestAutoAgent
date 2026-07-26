"""
API测试
测试FastAPI接口
"""
import pytest
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


class TestWorkflowAPI:
    """工作流API测试"""

    def test_execute_workflow_with_text(self):
        """测试执行工作流（文本方式）"""
        response = client.post(
            "/api/v1/workflows/execute",
            params={
                "requirement_text": "用户登录功能：用户名3-20字符，密码6-16字符",
                "project_id": "proj-test"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "workflow_id" in data["data"]

    def test_execute_workflow_with_invalid_text(self):
        """测试执行工作流（无效文本）"""
        response = client.post(
            "/api/v1/workflows/execute",
            params={
                "requirement_text": "",
                "project_id": "proj-test"
            }
        )
        
        assert response.status_code == 400

    def test_execute_workflow_from_requirement(self):
        """测试从已有需求执行工作流"""
        response = client.post(
            "/api/v1/workflows/execute/from-requirement",
            params={
                "requirement_id": "REQ-TEST001",
                "enable_bug_correlation": True,
                "enable_change_detection": False
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data

    def test_execute_parse_only(self):
        """测试仅解析需求"""
        response = client.post(
            "/api/v1/workflows/parse-only",
            params={
                "requirement_text": "用户注册功能需求",
                "project_id": "proj-test"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "requirement" in data["data"]

    def test_execute_generate_only(self):
        """测试仅生成用例"""
        # 先创建一个需求
        parse_response = client.post(
            "/api/v1/workflows/parse-only",
            params={
                "requirement_text": "用户搜索功能需求",
                "project_id": "proj-test"
            }
        )
        
        assert parse_response.status_code == 200
        requirement_id = parse_response.json()["data"]["requirement"]["req_id"]
        
        # 然后生成用例
        response = client.post(
            "/api/v1/workflows/generate-only",
            params={
                "requirement_id": requirement_id,
                "test_methods": "equivalence_class,boundary_value"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "test_cases" in data["data"]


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
        assert data["data"]["req_id"] == requirement_id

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
        assert data["data"]["title"] == "更新后的标题"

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
                "module": "测试模块",
                "requirement_id": "REQ-TEST001",
                "project_id": "proj-test",
                "test_method": "等价类划分",
                "priority": "P1",
                "preconditions": ["前置条件"],
                "steps": [
                    {"step_number": 1, "action": "操作1", "expected_result": "结果1"}
                ],
                "expected_result": "预期结果"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "test_id" in data["data"]

    def test_get_test_case(self):
        """测试获取测试用例"""
        # 先创建测试用例
        create_response = client.post(
            "/api/v1/testcases/",
            json={
                "title": "测试用例",
                "description": "测试描述",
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
        
        test_id = create_response.json()["data"]["test_id"]
        
        # 然后获取测试用例
        response = client.get(f"/api/v1/testcases/{test_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["test_id"] == test_id

    def test_export_test_cases(self):
        """测试导出测试用例"""
        response = client.get(
            "/api/v1/testcases/export",
            params={
                "format": "excel",
                "requirement_id": "REQ-TEST001"
            }
        )
        
        assert response.status_code == 200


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