"""自动化适用性评估与转化测试

关注三件事：
1. 评分能否把「稳定、重复、高频」的用例挑出来，并把不合适的挡在门外；
2. 转化产物是否是可用的结构化规格（动作/目标/值/断言/定位器缺口）；
3. 源用例被改过之后，已转化的用例能否被发现并同步，且不丢人工补的定位器。
"""
import pytest

from core.models.base import Priority, TestCaseStatus, TestMethod, TestCaseType
from data.entities.automation_entity import AutomationCaseEntity
from data.entities.testcase_entity import TestCaseEntity
from services.automation_service import (
    AutomationService,
    assess_case,
    build_spec,
    normalize_steps,
    parse_step,
    source_hash,
)

TEST_USER = "test-user-001"
API = "/api/v1/automation"


def _case(**overrides):
    payload = dict(
        test_id="TC-0001",
        title="错误密码连续登录锁定",
        test_type=TestCaseType.FUNCTIONAL.value,
        test_method=TestMethod.SCENARIO.value,
        priority=Priority.P1,
        status=TestCaseStatus.GENERATED,
        user_id=TEST_USER,
        project_id="PRJ-1",
        version=1,
        preconditions=["已存在有效账号"],
        steps=[
            {"step_number": 1, "action": "打开「登录页」", "expected_result": "登录页正常展示"},
            {"step_number": 2, "action": "在「用户名输入框」输入 test@example.com", "expected_result": ""},
            {"step_number": 3, "action": "在「密码输入框」输入 wrong-pass", "expected_result": ""},
            {"step_number": 4, "action": "点击「登录按钮」", "expected_result": "提示账号或密码错误"},
        ],
        expected_result="连续 5 次密码错误后账号锁定 15 分钟",
        test_data={"account": "test@example.com"},
    )
    payload.update(overrides)
    return TestCaseEntity(**payload)


def _insert(**overrides):
    from data import session_scope

    case = _case(**overrides)
    with session_scope() as session:
        session.add(case)
        session.flush()
        return case.test_id


class TestScoring:
    def test_stable_frequent_case_scores_high(self):
        result = assess_case(_case(), exec_count=4, suite_count=1)

        assert result["level"] == "high"
        assert result["score"] >= 75
        assert result["dimensions"]["stability"] == 35
        assert any(reason["code"] == "executed_frequently" for reason in result["reasons"])

    def test_subjective_and_external_dependencies_lower_stability(self):
        case = _case(
            title="登录页视觉美观检查",
            steps=[{"step_number": 1, "action": "打开「登录页」", "expected_result": "页面看起来美观"}],
            expected_result="界面风格统一，视觉效果舒适",
            test_data=None,
        )
        result = assess_case(case, exec_count=0, suite_count=0)

        assert result["dimensions"]["stability"] < 35
        codes = {reason["code"] for reason in result["reasons"]}
        assert "subjective" in codes

    def test_sms_dependency_is_penalised(self):
        case = _case(
            steps=[{"step_number": 1, "action": "点击「获取短信验证码」", "expected_result": "收到短信"}],
            expected_result="手机收到 6 位验证码",
            test_data=None,
        )
        result = assess_case(case)
        codes = {reason["code"] for reason in result["reasons"]}
        assert "external_dependency" in codes
        assert result["dimensions"]["stability"] <= 23

    def test_empty_case_is_blocked(self):
        case = _case(steps=[], expected_result="")
        result = assess_case(case)

        assert result["level"] == "unsuitable"
        assert result["blockers"][0]["code"] == "no_content"

    def test_reasons_are_balanced(self):
        """加减分理由分值之和必须等于总分，否则前端展示会自相矛盾。"""
        result = assess_case(_case(), exec_count=2, suite_count=0)
        total = sum(reason["points"] for reason in result["reasons"])
        assert total == result["score"]


class TestStepParsing:
    def test_quoted_field_then_value(self):
        parsed = parse_step("在「用户名输入框」输入 test@example.com")
        assert parsed == {"action": "input", "target": "用户名输入框", "value": "test@example.com"}

    def test_quoted_value(self):
        parsed = parse_step("在搜索框输入「张三」")
        assert parsed == {"action": "input", "target": "搜索框", "value": "张三"}

    def test_navigation_and_click(self):
        assert parse_step("打开「登录页」")["action"] == "navigate"
        assert parse_step("点击「登录按钮」")["action"] == "click"

    def test_string_steps_are_normalised(self):
        steps = normalize_steps(["打开购物车页面", {"step_number": 2, "action": "点击「结算」"}])
        assert [step["action"] for step in steps] == ["打开购物车页面", "点击「结算」"]
        assert steps[0]["expected_result"] == ""

    def test_stringified_dict_steps_are_recovered(self):
        """用例库批量导入会 str() 掉步骤对象，必须还原，否则目标元素全是乱码。"""
        raw = ["{'step_number': 1, 'action': '点击「登录按钮」', 'expected_result': '进入首页'}"]
        steps = normalize_steps(raw)

        assert steps[0]["action"] == "点击「登录按钮」"
        assert steps[0]["expected_result"] == "进入首页"
        assert parse_step(steps[0]["action"])["target"] == "登录按钮"


class TestSpecBuilding:
    def test_spec_has_actions_and_assertions(self):
        case = _case()
        spec = build_spec(case, assess_case(case))

        assert [step["action"] for step in spec["steps"]] == [
            "navigate", "input", "input", "click", "assert",
        ]
        assert spec["steps"][1]["value"] == "test@example.com"
        assert spec["steps"][1]["assertion"] == ""
        assert spec["assertions"][-1] == "连续 5 次密码错误后账号锁定 15 分钟"
        # 每步都还没定位器，如实计入待补数量
        assert spec["needs_locator"] == len(spec["steps"])
        assert spec["variables"] == {"account": "test@example.com"}


class TestConvertApi:
    def test_convert_creates_structured_case(self, client):
        test_id = _insert()

        response = client.post(f"{API}/convert", json={"test_ids": [test_id]})
        assert response.status_code == 200, response.text
        data = response.json()

        assert data["total"] == 1
        created = data["created"][0]
        assert created["auto_id"].startswith("AT-")
        assert created["source_test_id"] == test_id
        assert created["status"] == "draft"
        assert created["needs_locator"] > 0
        assert created["steps"][0]["action"] == "navigate"

    def test_second_convert_is_skipped(self, client):
        test_id = _insert()
        client.post(f"{API}/convert", json={"test_ids": [test_id]})

        response = client.post(f"{API}/convert", json={"test_ids": [test_id]})
        data = response.json()
        assert data["created"] == []
        assert "已转化" in data["skipped"][0]["reason"]

    def test_unsuitable_case_rejected_unless_allowed(self, client):
        test_id = _insert(steps=[], expected_result="")

        response = client.post(f"{API}/convert", json={"test_ids": [test_id]})
        assert response.json()["created"] == []

        response = client.post(
            f"{API}/convert", json={"test_ids": [test_id], "allow_low": True}
        )
        # 硬阻塞（没有步骤也没有预期结果）即使 allow_low 也不该放行
        assert response.json()["created"] == []

    def test_candidates_expose_assessment(self, client):
        _insert(test_id="TC-0001")
        _insert(test_id="TC-0002", title="登录页配色是否美观", expected_result="看起来舒服")

        response = client.get(f"{API}/candidates")
        assert response.status_code == 200
        items = {item["test_id"]: item for item in response.json()["items"]}
        assert items["TC-0001"]["score"] > items["TC-0002"]["score"]
        assert items["TC-0001"]["converted"] is None

    def test_candidates_min_level_filter(self, client):
        _insert(test_id="TC-0001")
        _insert(test_id="TC-0002", steps=[], expected_result="")

        response = client.get(f"{API}/candidates", params={"min_level": "medium"})
        ids = [item["test_id"] for item in response.json()["items"]]
        assert ids == ["TC-0001"]


class TestLocatorAndStatus:
    def test_cannot_mark_ready_before_locators_filled(self, client):
        test_id = _insert()
        auto = client.post(f"{API}/convert", json={"test_ids": [test_id]}).json()["created"][0]

        response = client.put(f"{API}/{auto['auto_id']}", json={"status": "ready"})
        assert response.status_code == 400
        assert "定位器" in response.json()["detail"]

    def test_filling_locators_makes_it_ready(self, client):
        test_id = _insert()
        auto = client.post(f"{API}/convert", json={"test_ids": [test_id]}).json()["created"][0]

        steps = [dict(step, selector=f"#{step['step_number']}") for step in auto["steps"]]
        response = client.put(f"{API}/{auto['auto_id']}", json={"steps": steps})
        assert response.status_code == 200
        updated = response.json()
        assert updated["needs_locator"] == 0
        assert updated["status"] == "ready"
        assert "已补齐" in (updated["notes"] or "")

    def test_other_user_cannot_touch(self, client):
        test_id = _insert()
        auto = client.post(f"{API}/convert", json={"test_ids": [test_id]}).json()["created"][0]

        from data import session_scope

        with session_scope() as session:
            session.query(AutomationCaseEntity).filter_by(auto_id=auto["auto_id"]).update(
                {"user_id": "someone-else"}
            )

        assert client.get(f"{API}/{auto['auto_id']}").status_code == 404
        assert client.put(f"{API}/{auto['auto_id']}", json={"notes": "x"}).status_code == 404
        assert client.delete(f"{API}/{auto['auto_id']}").status_code == 404


class TestDriftAndSync:
    def test_drift_detected_and_selectors_preserved(self, client):
        test_id = _insert()
        auto = client.post(f"{API}/convert", json={"test_ids": [test_id]}).json()["created"][0]

        steps = [dict(step, selector=f"css-{step['step_number']}") for step in auto["steps"]]
        client.put(f"{API}/{auto['auto_id']}", json={"steps": steps})

        # 改源用例：新增一步
        from data import session_scope

        with session_scope() as session:
            case = session.query(TestCaseEntity).filter_by(test_id=test_id).first()
            case.steps = list(case.steps) + [
                {"step_number": 5, "action": "点击「忘记密码链接」", "expected_result": "进入找回密码页"}
            ]
            case.version = 2

        drift = client.post(f"{API}/check-drift").json()
        assert [item["auto_id"] for item in drift["drifted"]] == [auto["auto_id"]]

        response = client.post(f"{API}/{auto['auto_id']}/sync")
        assert response.status_code == 200
        data = response.json()
        assert data["automation"]["needs_update"] is False
        assert data["restored_selectors"] == len(steps)
        # 新增步骤会占位，但原有定位器必须一个不丢
        preserved = [step["selector"] for step in data["automation"]["steps"] if step["selector"]]
        assert preserved == [f"css-{index}" for index in range(1, len(steps) + 1)]

    def test_check_without_drift_is_quiet(self, client):
        test_id = _insert()
        client.post(f"{API}/convert", json={"test_ids": [test_id]})

        assert client.post(f"{API}/check-drift").json()["drifted"] == []


class TestSummary:
    def test_summary_counts_both_sides(self, client):
        _insert(test_id="TC-0001")
        _insert(test_id="TC-0002", steps=[], expected_result="")
        client.post(f"{API}/convert", json={"test_ids": ["TC-0001"]})

        data = client.get(f"{API}/summary").json()
        assert data["assessment"]["total"] == 2
        assert data["automation"]["total"] == 1
        assert data["automation"]["draft"] == 1
        assert data["automation"]["needs_locator"] > 0


class TestServiceInternals:
    def test_source_hash_changes_with_content(self):
        case = _case()
        before = source_hash(case)
        case.title = "改了标题"
        assert source_hash(case) != before

    def test_next_auto_id_increments(self):
        from data import session_scope

        with session_scope() as session:
            service = AutomationService(session)
            assert service._next_auto_id(TEST_USER) == "AT-0001"
            session.add(
                AutomationCaseEntity(
                    auto_id="AT-0001",
                    user_id=TEST_USER,
                    source_test_id="TC-X",
                    title="x",
                    steps=[],
                )
            )
            session.flush()
            assert service._next_auto_id(TEST_USER) == "AT-0002"
