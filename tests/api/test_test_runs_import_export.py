"""JUnit XML 导入接口测试：用例映射、统计聚合、重复覆盖与用户隔离"""
import pytest
from fastapi.testclient import TestClient

from api.dependencies import get_current_user, get_current_user_id
from api.main import app
from services.auth_service import create_access_token

USER_ID = "test-user-001"
OTHER_USER = "test-user-002"

client = TestClient(app)
client.headers.update({"Authorization": f"Bearer {create_access_token(USER_ID)}"})

_MISSING = object()


@pytest.fixture(autouse=True)
def _override_auth():
    """临时覆盖鉴权，结束后恢复 conftest 设置的原始覆盖，避免影响其他测试模块"""
    previous_uid = app.dependency_overrides.get(get_current_user_id, _MISSING)
    previous_user = app.dependency_overrides.get(get_current_user, _MISSING)

    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": USER_ID,
        "username": "testuser",
    }
    yield

    for dependency, previous in (
        (get_current_user_id, previous_uid),
        (get_current_user, previous_user),
    ):
        if previous is _MISSING:
            app.dependency_overrides.pop(dependency, None)
        else:
            app.dependency_overrides[dependency] = previous


def _create_suite() -> str:
    response = client.post(
        "/api/v1/testcases/suites",
        json={"name": "JUnit 导入测试套件"},
    )
    assert response.status_code == 200, response.text
    return response.json()["suite_id"]


def _create_case(title: str) -> str:
    response = client.post(
        "/api/v1/testcases/",
        json={
            "title": title,
            "test_type": "功能测试",
            "test_method": "等价类划分",
            "priority": "P1",
            "expected_result": "操作成功",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["test_id"]


def _create_run(suite_id: str) -> str:
    response = client.post(
        "/api/v1/testcases/runs",
        json={"suite_id": suite_id, "environment": "test", "executor": "tester"},
    )
    assert response.status_code == 200, response.text
    return response.json()["run_id"]


def _import(run_id: str, content: bytes):
    return client.post(
        f"/api/v1/testcases/runs/{run_id}/import-junit",
        files={"file": ("junit.xml", content, "application/xml")},
        data={"executor": "ci-bot"},
    )


def test_import_junit_updates_run_stats():
    suite_id = _create_suite()
    passed_id = _create_case("通过用例")
    failed_id = _create_case("失败用例")
    blocked_id = _create_case("跳过用例")
    run_id = _create_run(suite_id)

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <testsuites>
      <testsuite name="regression">
        <testcase classname="{passed_id}" name="通过场景" time="0.5" />
        <testcase classname="{failed_id}" name="失败场景" time="1.5">
          <failure message="断言失败">Expected 1 got 2</failure>
        </testcase>
        <testcase name="{blocked_id}" time="0">
          <skipped message="环境缺失" />
        </testcase>
      </testsuite>
    </testsuites>""".encode("utf-8")

    response = _import(run_id, xml)
    assert response.status_code == 200, response.text
    summary = response.json()
    assert summary["total"] == 3
    assert summary["matched"] == 3
    assert summary["unmatched"] == 0
    assert summary["created"] == 3
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["blocked"] == 1

    detail = client.get(f"/api/v1/testcases/runs/{run_id}").json()
    assert detail["total_cases"] == 3
    assert detail["passed_count"] == 1
    assert detail["failed_count"] == 1
    assert detail["blocked_count"] == 1
    assert detail["status"] == "in_progress"
    assert detail["start_time"] is not None
    assert len(detail["executions"]) == 3

    failed = next(item for item in detail["executions"] if item["test_id"] == failed_id)
    assert failed["status"] == "failed"
    assert failed["error_message"] == "断言失败"
    assert failed["actual_result"] == "Expected 1 got 2"
    assert failed["execution_time"] == 1.5
    assert failed["executor"] == "ci-bot"


def test_import_junit_skips_unknown_cases():
    suite_id = _create_suite()
    run_id = _create_run(suite_id)

    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <testsuite name="regression">
      <testcase classname="TC-9999" name="不存在用例" time="0.1" />
    </testsuite>""".encode("utf-8")

    response = _import(run_id, xml)
    assert response.status_code == 200, response.text
    summary = response.json()
    assert summary["matched"] == 0
    assert summary["unmatched"] == 1
    assert summary["unmatched_cases"][0]["name"] == "不存在用例"
    assert summary["created"] == 0

    detail = client.get(f"/api/v1/testcases/runs/{run_id}").json()
    assert detail["total_cases"] == 0
    assert detail["executions"] == []


def test_reimport_overwrites_existing_execution():
    suite_id = _create_suite()
    test_id = _create_case("覆盖用例")
    run_id = _create_run(suite_id)

    first = _import(
        run_id,
        f'<testsuite><testcase classname="{test_id}" name="场景" time="0.2" /></testsuite>'.encode("utf-8"),
    )
    assert first.status_code == 200, first.text
    assert first.json()["created"] == 1

    second = _import(
        run_id,
        (
            f'<testsuite><testcase classname="{test_id}" name="场景" time="0.3">'
            f"<failure message=\"回归失败\" /></testcase></testsuite>"
        ).encode("utf-8"),
    )
    assert second.status_code == 200, second.text
    summary = second.json()
    assert summary["created"] == 0
    assert summary["updated"] == 1
    assert summary["passed"] == 0
    assert summary["failed"] == 1

    detail = client.get(f"/api/v1/testcases/runs/{run_id}").json()
    assert detail["total_cases"] == 1
    assert len(detail["executions"]) == 1
    assert detail["executions"][0]["status"] == "failed"
    assert detail["executions"][0]["execution_time"] == 0.3


def test_import_junit_returns_404_for_other_user_run():
    suite_id = _create_suite()
    run_id = _create_run(suite_id)

    app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": OTHER_USER,
        "username": "other",
    }

    xml = '<testsuite><testcase classname="TC-0001" name="场景" /></testsuite>'.encode("utf-8")
    response = _import(run_id, xml)

    assert response.status_code == 404


def test_import_invalid_xml_returns_400():
    suite_id = _create_suite()
    run_id = _create_run(suite_id)

    response = _import(run_id, b"<testsuites><testcase name='broken'>")

    assert response.status_code == 400
    assert "解析失败" in response.json()["detail"]


def test_import_rejects_doctype_entity():
    suite_id = _create_suite()
    run_id = _create_run(suite_id)

    xml = (
        b'<?xml version="1.0"?>'
        b'<!DOCTYPE testsuites [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        b"<testsuites><testcase name=\"&xxe;\" /></testsuites>"
    )
    response = _import(run_id, xml)

    assert response.status_code == 400
    assert "DTD" in response.json()["detail"]


def test_import_oversized_file_returns_400():
    suite_id = _create_suite()
    run_id = _create_run(suite_id)

    oversized = b"<testsuites>" + b" " * (5 * 1024 * 1024) + b"</testsuites>"
    response = _import(run_id, oversized)

    assert response.status_code == 400
    assert "5MB" in response.json()["detail"]
