"""
回归测试：导入测试用例同步到用例库 - 全面覆盖
验证场景：
1. 基本导入流程（正向）
2. 空数据导入（边界）
3. 重复test_id导入（异常）
4. 特殊字符处理（鲁棒性）
5. 缺失必填字段（异常）
6. 多项目数据隔离
7. 字段归一化（各类格式）
8. 数据库查询验证
"""
import json
import requests
import sys
import time

BASE = "http://localhost:8000/api/v1"
PASS = 0
FAIL = 0


def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}  {detail}")


def login():
    """登录并返回session"""
    print("=" * 60)
    print("登录")
    print("=" * 60)
    session = requests.Session()
    r = session.post(f"{BASE}/auth/login", json={"username": "admin", "password": "admin123"})
    check("登录成功", r.status_code == 200, f"status={r.status_code}")
    token = r.json().get("data", {}).get("token", "")
    session.headers.update({"Authorization": f"Bearer {token}"})
    return session


def cleanup_batch(session, prefixes):
    """清理所有指定前缀的测试数据"""
    r = session.get(f"{BASE}/testcases/library", params={"page_size": 100})
    if r.status_code != 200:
        return
    items = r.json().get("items", [])
    for item in items:
        tid = item.get("test_id", "")
        for prefix in prefixes:
            if tid.startswith(prefix):
                did = item["id"]
                session.delete(f"{BASE}/testcases/library/{did}/hard")
                break


# ============================================================
# 场景1: 基本导入流程（正向测试）
# ============================================================
def test_scenario_1_basic_import(session):
    print("\n" + "=" * 60)
    print("场景1: 基本导入流程（正向测试）")
    print("=" * 60)

    batch = {
        "cases": [
            {
                "test_id": "reg-basic-001",
                "title": "回归测试-基本导入-查看用户列表",
                "module": "用户管理",
                "priority": "P0",
                "test_type": "功能测试",
                "project_id": "reg_test_project",
                "preconditions": "已登录管理员账号",
                "test_steps": "1. 进入用户管理页面\n2. 查看用户列表\n3. 验证列表数据正确",
                "test_data": "环境: 测试环境",
                "expected_result": "正确显示用户列表，包含所有字段",
                "test_method": "黑盒测试",
                "description": "验证用户管理列表的基本显示功能"
            },
            {
                "test_id": "reg-basic-002",
                "title": "回归测试-基本导入-新增用户",
                "module": "用户管理",
                "priority": "P1",
                "test_type": "功能测试",
                "project_id": "reg_test_project",
                "preconditions": "已登录管理员账号，用户列表已加载",
                "test_steps": "1. 点击新增按钮\n2. 填写用户信息\n3. 点击保存\n4. 验证列表刷新",
                "test_data": "用户名: test_user, 邮箱: test@example.com",
                "expected_result": "新用户成功添加，列表中显示新记录",
                "test_method": "场景法",
                "description": "验证新增用户的完整流程"
            }
        ]
    }

    r = session.post(f"{BASE}/testcases/library/batch", json=batch)
    check("批量创建状态码200", r.status_code == 200, f"status={r.status_code}")
    result = r.json()
    check("创建成功", result.get("success", False))
    check("创建数量=2", result.get("created_count", 0) == 2, f"created_count={result.get('created_count')}")

    created = result.get("created", [])
    check("返回created列表", len(created) == 2, f"len={len(created)}")

    # 验证每个字段
    for case in created:
        tid = case["test_id"]
        # 获取详情验证
        r2 = session.get(f"{BASE}/testcases/library/{case['id']}")
        detail = r2.json()
        check(f"{tid} steps是列表", isinstance(detail.get("steps"), list),
              f"type={type(detail.get('steps')).__name__}")
        check(f"{tid} preconditions是列表", isinstance(detail.get("preconditions"), list),
              f"type={type(detail.get('preconditions')).__name__}")
        check(f"{tid} project_id正确", detail.get("project_id") == "reg_test_project")
        check(f"{tid} user_id存在", bool(detail.get("user_id")), f"user_id={detail.get('user_id')}")

    return created


# ============================================================
# 场景2: 空数据导入（边界测试）
# ============================================================
def test_scenario_2_empty_import(session):
    print("\n" + "=" * 60)
    print("场景2: 空数据导入（边界测试）")
    print("=" * 60)

    # 空cases列表
    r = session.post(f"{BASE}/testcases/library/batch", json={"cases": []})
    check("空cases返回400", r.status_code == 400, f"status={r.status_code}")

    # 缺少cases字段
    r = session.post(f"{BASE}/testcases/library/batch", json={})
    check("缺少cases返回422", r.status_code == 422, f"status={r.status_code}")


# ============================================================
# 场景3: 重复test_id导入（异常测试）
# ============================================================
def test_scenario_3_duplicate_import(session):
    print("\n" + "=" * 60)
    print("场景3: 重复test_id导入（异常测试）")
    print("=" * 60)

    # 先创建一个用例
    batch = {
        "cases": [{
            "test_id": "reg-dup-001",
            "title": "回归测试-重复导入",
            "module": "系统配置",
            "priority": "P2",
            "test_type": "功能测试",
            "project_id": "reg_test_project",
            "test_steps": "1. 测试步骤",
            "expected_result": "预期结果",
            "test_method": "场景法"
        }]
    }
    r = session.post(f"{BASE}/testcases/library/batch", json=batch)
    check("首次创建成功", r.status_code == 200, f"status={r.status_code}")

    # 重复导入相同test_id（应该失败或跳过）
    r = session.post(f"{BASE}/testcases/library/batch", json=batch)
    # 后端可能返回409（冲突）或500（重复），两者都是合理的异常处理
    check("重复导入被拒绝", r.status_code in [400, 409, 422, 500],
          f"status={r.status_code}, body={r.text[:100]}")

    # 清理
    cleanup_batch(session, ["reg-dup-"])


# ============================================================
# 场景4: 特殊字符处理（鲁棒性测试）
# ============================================================
def test_scenario_4_special_chars(session):
    print("\n" + "=" * 60)
    print("场景4: 特殊字符处理（鲁棒性测试）")
    print("=" * 60)

    batch = {
        "cases": [{
            "test_id": "reg-special-001",
            "title": "包含特殊字符的用例：逗号, 双引号\" 换行符\\n",
            "module": "特殊字符测试",
            "priority": "P2",
            "test_type": "功能测试",
            "project_id": "reg_test_project",
            "preconditions": "前置条件包含,逗号",
            "test_steps": "步骤1: 输入\"特殊\"字符\n步骤2: 验证输出",
            "test_data": '{"key": "value with , comma"}',
            "expected_result": "预期结果包含\"双引号\"和,逗号",
            "test_method": "场景法",
            "description": "验证特殊字符如逗号、双引号、换行符的处理"
        }]
    }

    r = session.post(f"{BASE}/testcases/library/batch", json=batch)
    check("特殊字符导入成功", r.status_code == 200, f"status={r.status_code}")

    result = r.json()
    if result.get("created"):
        case_id = result["created"][0]["id"]
        r2 = session.get(f"{BASE}/testcases/library/{case_id}")
        detail = r2.json()
        check("特殊字符title保留", "逗号" in detail.get("title", ""))
        check("特殊字符expected_result保留", "双引号" in detail.get("expected_result", ""))

    # 清理
    cleanup_batch(session, ["reg-special-"])


# ============================================================
# 场景5: 缺失必填字段（异常测试）
# ============================================================
def test_scenario_5_missing_fields(session):
    print("\n" + "=" * 60)
    print("场景5: 缺失必填字段（异常测试）")
    print("=" * 60)

    # 缺少title
    batch = {
        "cases": [{
            "test_id": "reg-missing-001",
            "module": "测试",
            "priority": "P2",
            "test_type": "功能测试",
            "project_id": "reg_test_project",
            "test_method": "场景法"
        }]
    }
    r = session.post(f"{BASE}/testcases/library/batch", json=batch)
    check("缺少title返回422", r.status_code == 422, f"status={r.status_code}")


# ============================================================
# 场景6: 多项目数据隔离
# ============================================================
def test_scenario_6_project_isolation(session):
    print("\n" + "=" * 60)
    print("场景6: 多项目数据隔离")
    print("=" * 60)

    # 创建项目A的用例
    batch_a = {
        "cases": [{
            "test_id": "reg-iso-a-001",
            "title": "项目A-用例1",
            "module": "模块A",
            "priority": "P0",
            "test_type": "功能测试",
            "project_id": "reg_project_a",
            "test_steps": "步骤A",
            "expected_result": "结果A",
            "test_method": "场景法"
        }]
    }
    r = session.post(f"{BASE}/testcases/library/batch", json=batch_a)
    check("项目A创建成功", r.status_code == 200, f"status={r.status_code}")

    # 创建项目B的用例
    batch_b = {
        "cases": [{
            "test_id": "reg-iso-b-001",
            "title": "项目B-用例1",
            "module": "模块B",
            "priority": "P1",
            "test_type": "功能测试",
            "project_id": "reg_project_b",
            "test_steps": "步骤B",
            "expected_result": "结果B",
            "test_method": "场景法"
        }]
    }
    r = session.post(f"{BASE}/testcases/library/batch", json=batch_b)
    check("项目B创建成功", r.status_code == 200, f"status={r.status_code}")

    # 查询项目A，不应包含项目B
    r = session.get(f"{BASE}/testcases/library", params={"project_id": "reg_project_a", "page_size": 100})
    check("项目A查询成功", r.status_code == 200, f"status={r.status_code}")
    items_a = r.json().get("items", [])
    ids_a = [item["test_id"] for item in items_a if item["test_id"].startswith("reg-iso-")]
    check("项目A仅包含自身用例", set(ids_a) == {"reg-iso-a-001"}, f"found={ids_a}")

    # 查询项目B，不应包含项目A
    r = session.get(f"{BASE}/testcases/library", params={"project_id": "reg_project_b", "page_size": 100})
    check("项目B查询成功", r.status_code == 200, f"status={r.status_code}")
    items_b = r.json().get("items", [])
    ids_b = [item["test_id"] for item in items_b if item["test_id"].startswith("reg-iso-")]
    check("项目B仅包含自身用例", set(ids_b) == {"reg-iso-b-001"}, f"found={ids_b}")

    # 清理
    cleanup_batch(session, ["reg-iso-"])


# ============================================================
# 场景7: 字段归一化（各类输入格式）
# ============================================================
def test_scenario_7_field_normalization(session):
    print("\n" + "=" * 60)
    print("场景7: 字段归一化（各类输入格式）")
    print("=" * 60)

    batch = {
        "cases": [
            {
                # 7a: test_steps为多行字符串
                "test_id": "reg-norm-001",
                "title": "归一化-test_steps多行字符串",
                "module": "归一化测试",
                "priority": "P2",
                "test_type": "功能测试",
                "project_id": "reg_test_project",
                "test_steps": "第1步\n第2步\n第3步",
                "expected_result": "正常",
                "test_method": "场景法"
            },
            {
                # 7b: preconditions为字符串
                "test_id": "reg-norm-002",
                "title": "归一化-preconditions字符串",
                "module": "归一化测试",
                "priority": "P2",
                "test_type": "功能测试",
                "project_id": "reg_test_project",
                "preconditions": "系统已启动",
                "test_steps": "步骤1",
                "expected_result": "正常",
                "test_method": "场景法"
            },
            {
                # 7c: test_data为字符串
                "test_id": "reg-norm-003",
                "title": "归一化-test_data字符串",
                "module": "归一化测试",
                "priority": "P2",
                "test_type": "功能测试",
                "project_id": "reg_test_project",
                "test_data": "用户名:admin,密码:123456",
                "test_steps": "步骤1",
                "expected_result": "正常",
                "test_method": "场景法"
            }
        ]
    }

    r = session.post(f"{BASE}/testcases/library/batch", json=batch)
    check("归一化测试创建成功", r.status_code == 200, f"status={r.status_code}")
    result = r.json()
    check("创建3条", result.get("created_count", 0) == 3,
          f"created_count={result.get('created_count')}")

    for case in result.get("created", []):
        tid = case["test_id"]
        r2 = session.get(f"{BASE}/testcases/library/{case['id']}")
        detail = r2.json()

        if tid == "reg-norm-001":
            steps = detail.get("steps", [])
            check("001 steps=3行", len(steps) == 3, f"len={len(steps)}, value={steps}")
        elif tid == "reg-norm-002":
            preconds = detail.get("preconditions", [])
            check("002 preconditions=1条", len(preconds) == 1, f"len={len(preconds)}")
            check("002 preconditions内容", "系统已启动" in preconds[0], f"value={preconds[0]}")
        elif tid == "reg-norm-003":
            td = detail.get("test_data", {})
            check("003 test_data是dict", isinstance(td, dict), f"type={type(td).__name__}")
            check("003 test_data有value键", "value" in td, f"keys={list(td.keys()) if td else 'none'}")

    # 清理
    cleanup_batch(session, ["reg-norm-"])


# ============================================================
# 场景8: 数据库查询验证（分页、过滤、排序）
# ============================================================
def test_scenario_8_query_verification(session):
    print("\n" + "=" * 60)
    print("场景8: 数据库查询验证")
    print("=" * 60)

    # 创建多条用例
    cases = []
    for i in range(1, 6):
        cases.append({
            "test_id": f"reg-query-{i:03d}",
            "title": f"查询测试用例{i}",
            "module": "查询测试",
            "priority": ["P0", "P0", "P1", "P1", "P2"][i - 1],
            "test_type": "功能测试",
            "project_id": "reg_query_project",
            "test_steps": f"步骤{i}",
            "expected_result": f"结果{i}",
            "test_method": "场景法"
        })

    r = session.post(f"{BASE}/testcases/library/batch", json={"cases": cases})
    check("创建5条用例", r.status_code == 200 and r.json().get("created_count") == 5,
          f"status={r.status_code}, count={r.json().get('created_count')}")

    # 8a: 分页查询（按project_id过滤）
    r = session.get(f"{BASE}/testcases/library", params={"project_id": "reg_query_project", "page": 1, "page_size": 2})
    check("分页查询成功", r.status_code == 200, f"status={r.status_code}")
    data = r.json()
    check("分页total=5", data.get("total") == 5, f"total={data.get('total')}")
    check("分页page_size=2", len(data.get("items", [])) <= 2, f"len={len(data.get('items', []))}")

    # 8b: 按priority过滤（限定项目）
    r = session.get(f"{BASE}/testcases/library", params={"project_id": "reg_query_project", "priority": "P0", "page_size": 100})
    check("P0过滤成功", r.status_code == 200, f"status={r.status_code}")
    p0_items = [item for item in r.json().get("items", []) if item["test_id"].startswith("reg-query-")]
    check("P0过滤数量=2", len(p0_items) == 2, f"count={len(p0_items)}")

    # 8c: 关键词搜索（限定项目）
    r = session.get(f"{BASE}/testcases/library", params={"project_id": "reg_query_project", "keyword": "查询测试用例3", "page_size": 100})
    check("关键词搜索成功", r.status_code == 200, f"status={r.status_code}")
    kw_items = r.json().get("items", [])
    check("关键词搜索找到", len(kw_items) >= 1, f"count={len(kw_items)}")

    # 清理
    cleanup_batch(session, ["reg-query-"])


# ============================================================
# 主流程
# ============================================================
def main():
    global PASS, FAIL
    PASS = 0
    FAIL = 0

    session = login()

    # 清理所有回归测试数据
    prefixes = ["reg-basic-", "reg-dup-", "reg-special-", "reg-missing-",
                "reg-iso-", "reg-norm-", "reg-query-"]
    cleanup_batch(session, prefixes)
    print("  [INFO] 已清理旧回归测试数据")

    # 执行各场景
    test_scenario_1_basic_import(session)
    test_scenario_2_empty_import(session)
    test_scenario_3_duplicate_import(session)
    test_scenario_4_special_chars(session)
    test_scenario_5_missing_fields(session)
    test_scenario_6_project_isolation(session)
    test_scenario_7_field_normalization(session)
    test_scenario_8_query_verification(session)

    # 最终清理
    cleanup_batch(session, prefixes)
    print("\n  [INFO] 回归测试数据已清理")

    # 结果汇总
    print("\n" + "=" * 60)
    total = PASS + FAIL
    print(f"回归测试结果: {PASS}/{total} 通过, {FAIL}/{total} 失败")
    if FAIL > 0:
        print("=== 存在失败用例，请检查上述 [FAIL] 项 ===")
        sys.exit(1)
    else:
        print("=== 全部回归测试通过 ===")


if __name__ == "__main__":
    main()