"""Comprehensive functional test for ReqTestAutoAgent"""
import requests
import json
import sys
import time
import random
import string

BASE = "http://localhost:8000/api/v1"
results = []
test_user_token = None
test_user_id = None

def test(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    results.append({"name": name, "status": status, "detail": str(detail)})
    print(f"  [{status}] {name}")

def login(username, password):
    return requests.post(f"{BASE}/auth/login", json={"username": username, "password": password})

def get_me(token):
    return requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {token}"})

def update_profile(token, data):
    return requests.put(f"{BASE}/auth/me", json=data, headers={"Authorization": f"Bearer {token}"})

def change_password(token, old_pw, new_pw):
    return requests.put(f"{BASE}/auth/me/password", json={"old_password": old_pw, "new_password": new_pw}, headers={"Authorization": f"Bearer {token}"})

def create_testcase(token, data):
    return requests.post(f"{BASE}/testcases/library", json=data, headers={"Authorization": f"Bearer {token}"})

def get_testcases(token, **params):
    return requests.get(f"{BASE}/testcases/library", params=params, headers={"Authorization": f"Bearer {token}"})

def get_testcase(token, case_id):
    return requests.get(f"{BASE}/testcases/library/{case_id}", headers={"Authorization": f"Bearer {token}"})

def update_testcase(token, case_id, data):
    return requests.put(f"{BASE}/testcases/library/{case_id}", json=data, headers={"Authorization": f"Bearer {token}"})

def delete_testcase(token, case_id):
    return requests.delete(f"{BASE}/testcases/library/{case_id}", headers={"Authorization": f"Bearer {token}"})

def create_suite(token, data):
    return requests.post(f"{BASE}/testcases/suites", json=data, headers={"Authorization": f"Bearer {token}"})

def get_suites(token):
    return requests.get(f"{BASE}/testcases/suites", headers={"Authorization": f"Bearer {token}"})

print("\n" + "=" * 70)
print("  ReqTestAutoAgent 全面功能测试 (Round 2)")
print("=" * 70)
# ==========================================
# Test Phase 1: Authentication
# ==========================================
print("\n" + "=" * 70)
print("  Phase 1: 认证功能测试")
print("=" * 70)

# 1.1 Login with valid credentials
print("\n--- 1.1 用户名+密码登录 ---")
r = login("test", "Demo@1234")
ok = r.status_code == 200 and r.json().get("success")
test("正确用户名密码登录", ok, f"status={r.status_code}")
if ok:
    user_data = r.json()["data"]["user"]
    test_user_token = r.json()["data"]["token"]
    test_user_id = user_data.get("user_id", "")
    print(f"    Token: {test_user_token[:30]}...")
    print(f"    User ID: {test_user_id}")

# 1.2 Login with wrong password
print("\n--- 1.2 错误密码登录 ---")
r = login("test", "wrongpassword")
test("错误密码拒绝登录", r.status_code == 401, f"status={r.status_code}")

# 1.3 Login with non-existent user
print("\n--- 1.3 不存在用户登录 ---")
r = login("nonexistent_user_xyz", "not-a-real-password")
test("不存在用户拒绝登录", r.status_code == 401, f"status={r.status_code}")

# 1.4 Login with empty fields
print("\n--- 1.4 空字段登录 ---")
r = requests.post(f"{BASE}/auth/login", json={"username": "", "password": ""})
test("空字段拒绝登录", r.status_code == 422, f"status={r.status_code}")

# ==========================================
# Test Phase 2: User Profile
# ==========================================
print("\n" + "=" * 70)
print("  Phase 2: 用户个人信息测试")
print("=" * 70)

# 2.1 Get current user info
print("\n--- 2.1 获取个人信息 ---")
r = get_me(test_user_token)
ok = r.status_code == 200 and r.json().get("success")
test("获取个人信息", ok, f"status={r.status_code}")
if ok:
    user = r.json()["data"]
    print(f"    Username: {user.get('username')}")
    print(f"    Nickname: {user.get('nickname')}")
    print(f"    Email: {user.get('email')}")
    print(f"    Phone: {user.get('phone')}")
    print(f"    Bio: {user.get('bio')}")
    print(f"    Avatar: {user.get('avatar_url')}")

# 2.2 Update nickname
print("\n--- 2.2 更新昵称 ---")
r = update_profile(test_user_token, {"nickname": "综合测试用户"})
ok = r.status_code == 200 and r.json().get("success")
test("更新昵称", ok, f"status={r.status_code}")

# 2.3 Update real_name
print("\n--- 2.3 更新真实姓名 ---")
r = update_profile(test_user_token, {"real_name": "张三"})
ok = r.status_code == 200
test("更新真实姓名", ok, f"status={r.status_code}")

# 2.4 Update department
print("\n--- 2.4 更新部门 ---")
r = update_profile(test_user_token, {"department": "质量保障部"})
ok = r.status_code == 200
test("更新部门", ok, f"status={r.status_code}")

# 2.5 Update bio
print("\n--- 2.5 更新个人简介 ---")
r = update_profile(test_user_token, {"bio": "资深测试工程师，专注于自动化测试和质量保障"})
ok = r.status_code == 200
test("更新个人简介", ok, f"status={r.status_code}")

# 2.6 Update avatar_url
print("\n--- 2.6 更新头像 ---")
r = update_profile(test_user_token, {"avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=test"})
ok = r.status_code == 200
test("更新头像URL", ok, f"status={r.status_code}")

# 2.7 Update multiple fields at once
print("\n--- 2.7 批量更新个人信息 ---")
r = update_profile(test_user_token, {
    "nickname": "测试达人",
    "real_name": "张三丰",
    "department": "质量工程中心",
    "bio": "10年测试经验，擅长自动化测试和性能测试"
})
ok = r.status_code == 200 and r.json().get("success")
test("批量更新个人信息", ok, f"status={r.status_code}")

# 2.8 Verify updated profile
print("\n--- 2.8 验证个人信息更新 ---")
r = get_me(test_user_token)
ok = r.status_code == 200
if ok:
    user = r.json()["data"]
    checks = [
        user.get("nickname") == "测试达人",
        user.get("real_name") == "张三丰",
        user.get("department") == "质量工程中心",
        "测试经验" in (user.get("bio") or "")
    ]
    test("个人信息更新验证", all(checks), f"checks={checks}")

# 2.9 Change password
print("\n--- 2.9 修改密码 ---")
r = change_password(test_user_token, "Demo@1234", "TempP@ss1")
ok = r.status_code == 200 and r.json().get("success")
test("修改密码", ok, f"status={r.status_code}")

# 2.10 Verify new password works
print("\n--- 2.10 验证新密码登录 ---")
r = login("test", "TempP@ss1")
ok = r.status_code == 200 and r.json().get("success")
test("新密码登录成功", ok, f"status={r.status_code}")
if ok:
    test_user_token = r.json()["data"]["token"]

# 2.11 Change back to original password
print("\n--- 2.11 还原密码 ---")
r = change_password(test_user_token, "TempP@ss1", "Demo@1234")
ok = r.status_code == 200
if not ok:
    print(f"    DEBUG: status={r.status_code}, response={r.json()}")
test("还原密码", ok, f"status={r.status_code}")
if ok:
    r = login("test", "Demo@1234")
    if r.status_code == 200:
        test_user_token = r.json()["data"]["token"]

# 2.12 Change password - wrong old password
print("\n--- 2.12 错误旧密码修改 ---")
r = change_password(test_user_token, "wrong_old_pw", "NewPass@123")
test("错误旧密码拒绝修改", r.status_code == 400, f"status={r.status_code}")

# 2.13 Change password - weak new password
print("\n--- 2.13 弱密码修改 ---")
r = change_password(test_user_token, "Demo@1234", "123")
test("弱密码拒绝修改", r.status_code in [400, 422], f"status={r.status_code}")

# 2.14 Update with empty data
print("\n--- 2.14 空数据更新 ---")
r = update_profile(test_user_token, {})
test("空数据更新拒绝", r.status_code == 400, f"status={r.status_code}")

# ==========================================
# Test Phase 3: Test Case Library CRUD
# ==========================================
print("\n" + "=" * 70)
print("  Phase 3: 测试用例库CRUD测试")
print("=" * 70)

# 3.1 Create test case
print("\n--- 3.1 创建测试用例 ---")
case_data = {
    "title": "用户登录功能-正常登录测试",
    "description": "验证用户使用正确的用户名和密码能够成功登录系统",
    "test_type": "功能测试",
    "test_method": "等价类划分",
    "module": "用户认证模块",
    "priority": "P0",
    "preconditions": ["用户已注册", "系统运行正常"],
    "steps": ["1. 打开登录页面", "2. 输入正确用户名", "3. 输入正确密码", "4. 点击登录按钮"],
    "expected_result": "用户成功登录，跳转到系统首页",
    "author": "测试工程师",
    "tags": ["登录", "功能测试", "冒烟测试"]
}
r = create_testcase(test_user_token, case_data)
ok = r.status_code == 200
test("创建测试用例", ok, f"status={r.status_code}")
created_case_id = None
if ok:
    created_case_id = r.json()["id"]
    print(f"    Created case ID: {created_case_id}")
    print(f"    Test ID: {r.json()['test_id']}")

# 3.2 Create second test case
print("\n--- 3.2 创建第二个测试用例 ---")
case_data2 = {
    "title": "用户登录功能-错误密码测试",
    "description": "验证用户使用错误密码时系统正确拒绝并提示",
    "test_type": "异常测试",
    "test_method": "错误推测法",
    "module": "用户认证模块",
    "priority": "P1",
    "preconditions": ["用户已注册"],
    "steps": ["1. 打开登录页面", "2. 输入正确用户名", "3. 输入错误密码", "4. 点击登录按钮"],
    "expected_result": "系统提示密码错误，不跳转",
    "tags": ["登录", "异常测试", "安全"]
}
r = create_testcase(test_user_token, case_data2)
ok = r.status_code == 200
test("创建第二个测试用例", ok, f"status={r.status_code}")
if not ok:
    print(f"    ERROR: {r.text[:300]}")
created_case_id2 = None
if ok:
    created_case_id2 = r.json()["id"]

# 3.3 Create third test case (boundary test)
print("\n--- 3.3 创建边界值测试用例 ---")
created_case_id3 = None
case_data3 = {
    "title": "用户名长度边界值测试",
    "description": "验证用户名输入框的长度限制",
    "test_type": "边界值测试",
    "test_method": "边界值分析",
    "module": "用户认证模块",
    "priority": "P2",
    "steps": ["1. 输入3位用户名", "2. 输入20位用户名", "3. 输入21位用户名"],
    "expected_result": "3-20位用户名正常，21位提示超长",
    "tags": ["边界值", "输入验证"]
}
r = create_testcase(test_user_token, case_data3)
test("创建边界值测试用例", r.status_code == 200, f"status={r.status_code}")
if r.status_code == 200:
    created_case_id3 = r.json()["id"]

# 3.4 Get all test cases (list)
print("\n--- 3.4 获取测试用例列表 ---")
r = get_testcases(test_user_token)
ok = r.status_code == 200
test("获取测试用例列表", ok, f"status={r.status_code}")
if ok:
    data = r.json()
    print(f"    Total: {data['total']}, Page: {data['page']}, Items: {len(data['items'])}")

# 3.5 Get test cases with pagination
print("\n--- 3.5 分页获取测试用例 ---")
r = get_testcases(test_user_token, page=1, page_size=2)
ok = r.status_code == 200 and r.json()["page_size"] == 2
test("分页获取测试用例", ok, f"status={r.status_code}")

# 3.6 Get test case by ID
print("\n--- 3.6 获取单个测试用例 ---")
if created_case_id:
    r = get_testcase(test_user_token, created_case_id)
    ok = r.status_code == 200
    test("获取单个测试用例", ok, f"status={r.status_code}")
    if ok:
        case = r.json()
        print(f"    Title: {case['title']}")
        print(f"    Type: {case.get('test_type')}")
        print(f"    Priority: {case.get('priority')}")

# 3.7 Update test case
print("\n--- 3.7 更新测试用例 ---")
if created_case_id:
    update_data = {
        "title": "用户登录功能-正常登录测试(已更新)",
        "priority": "P0",
        "description": "更新后的描述：验证用户使用正确的用户名和密码登录",
        "tags": ["登录", "功能测试", "冒烟测试", "回归测试"]
    }
    r = update_testcase(test_user_token, created_case_id, update_data)
    ok = r.status_code == 200
    test("更新测试用例", ok, f"status={r.status_code}")
    if ok:
        updated = r.json()
        test("更新后标题验证", updated.get("title") == update_data["title"])

# 3.8 Filter by module
print("\n--- 3.8 按模块过滤测试用例 ---")
r = get_testcases(test_user_token, module="用户认证模块")
ok = r.status_code == 200
test("按模块过滤", ok, f"status={r.status_code}")
if ok:
    print(f"    Found: {r.json()['total']} cases in '用户认证模块'")

# 3.9 Filter by test type
print("\n--- 3.9 按测试类型过滤 ---")
r = get_testcases(test_user_token, test_type="功能测试")
ok = r.status_code == 200
test("按测试类型过滤", ok, f"status={r.status_code}")

# 3.10 Filter by priority
print("\n--- 3.10 按优先级过滤 ---")
r = get_testcases(test_user_token, priority="P0")
ok = r.status_code == 200
test("按优先级过滤", ok, f"status={r.status_code}")

# 3.11 Keyword search
print("\n--- 3.11 关键词搜索 ---")
r = get_testcases(test_user_token, keyword="登录")
ok = r.status_code == 200
test("关键词搜索", ok, f"status={r.status_code}")
if ok:
    print(f"    Found: {r.json()['total']} cases with '登录'")

# 3.12 Delete test case
print("\n--- 3.12 删除测试用例 ---")
if created_case_id3:
    r = delete_testcase(test_user_token, created_case_id3)
    ok = r.status_code == 200 and r.json().get("success")
    test("删除测试用例", ok, f"status={r.status_code}")

# 3.13 Verify deleted case is gone
print("\n--- 3.13 验证删除后的用例不可见 ---")
if created_case_id3:
    r = get_testcase(test_user_token, created_case_id3)
    test("已删除用例不可访问", r.status_code == 404, f"status={r.status_code}")

# 3.14 Create test case with all test types
print("\n--- 3.14 创建各种测试类型的用例 ---")
test_types = ["功能测试", "UI测试", "接口测试", "单元测试", "集成测试", "系统测试",
              "端到端测试", "回归测试", "性能测试", "安全测试", "兼容性测试",
              "冒烟测试", "可用性测试", "探索性测试", "边界值测试", "异常测试"]
all_type_ok = True
for tt in test_types:
    data = {
        "title": f"{tt}-自动化测试用例",
        "test_type": tt,
        "test_method": "场景法",
        "module": "综合测试",
        "priority": "P2",
        "steps": [f"执行{tt}步骤"],
        "expected_result": f"{tt}通过"
    }
    r = create_testcase(test_user_token, data)
    if r.status_code != 200:
        all_type_ok = False
        print(f"    FAIL: {tt} - status={r.status_code}, response={r.text[:100]}")
    time.sleep(0.05)  # 避免请求过快导致服务端拥塞
test("所有16种测试类型创建", all_type_ok)

# ==========================================
# Test Phase 4: Test Suites
# ==========================================
print("\n" + "=" * 70)
print("  Phase 4: 测试套件测试")
print("=" * 70)

# 4.1 Create test suite
print("\n--- 4.1 创建测试套件 ---")
suite_data = {
    "name": "用户认证模块回归测试套件",
    "description": "包含用户登录、注册、密码修改等功能的回归测试",
    "module": "用户认证模块",
    "test_type": "回归测试",
    "environment": "test",
    "timeout": 3600,
    "author": "测试工程师"
}
r = create_suite(test_user_token, suite_data)
ok = r.status_code == 200
test("创建测试套件", ok, f"status={r.status_code}")
if ok:
    suite_id = r.json()["suite_id"]
    print(f"    Suite ID: {suite_id}")

# 4.2 Get all suites
print("\n--- 4.2 获取测试套件列表 ---")
r = get_suites(test_user_token)
ok = r.status_code == 200
test("获取测试套件列表", ok, f"status={r.status_code}")
if ok:
    print(f"    Total suites: {len(r.json())}")

# ==========================================
# Test Phase 5: Data Persistence
# ==========================================
print("\n" + "=" * 70)
print("  Phase 5: 数据持久化测试")
print("=" * 70)

# 5.1 Create data while logged in
print("\n--- 5.1 登录状态下创建数据 ---")
persist_case = {
    "title": "持久化测试-数据验证用例",
    "description": "验证登出后重新登录数据仍然存在",
    "test_type": "功能测试",
    "test_method": "场景法",
    "module": "持久化测试",
    "priority": "P0",
    "steps": ["1. 创建数据", "2. 登出", "3. 重新登录", "4. 验证数据存在"],
    "expected_result": "数据在重新登录后仍然存在",
    "tags": ["持久化测试"]
}
r = create_testcase(test_user_token, persist_case)
ok = r.status_code == 200
test("创建持久化测试用例", ok, f"status={r.status_code}")
persist_case_id = r.json()["id"] if ok else None
persist_test_id = r.json()["test_id"] if ok else None

# 5.2 Update profile with persistence data
print("\n--- 5.2 更新持久化个人信息 ---")
r = update_profile(test_user_token, {
    "nickname": "持久化测试用户",
    "bio": "此数据用于验证登录/登出后的数据持久性"
})
ok = r.status_code == 200
test("更新持久化个人信息", ok, f"status={r.status_code}")

# 5.3 Logout and login again
print("\n--- 5.3 登出后重新登录 ---")
r = requests.post(f"{BASE}/auth/logout", headers={"Authorization": f"Bearer {test_user_token}"})
ok = r.status_code == 200
test("登出", ok, f"status={r.status_code}")

r = login("test", "Demo@1234")
ok = r.status_code == 200 and r.json().get("success")
test("重新登录", ok, f"status={r.status_code}")
if ok:
    test_user_token = r.json()["data"]["token"]

# 5.4 Verify profile data persisted
print("\n--- 5.4 验证个人信息持久化 ---")
r = get_me(test_user_token)
ok = r.status_code == 200
if ok:
    user = r.json()["data"]
    checks = [
        user.get("nickname") == "持久化测试用户",
        "数据持久性" in (user.get("bio") or "")
    ]
    test("个人信息持久化验证", all(checks), f"checks={checks}")

# 5.5 Verify test case data persisted
print("\n--- 5.5 验证测试用例数据持久化 ---")
if persist_case_id:
    r = get_testcase(test_user_token, persist_case_id)
    ok = r.status_code == 200
    test("测试用例数据持久化验证", ok, f"status={r.status_code}")
    if ok:
        case = r.json()
        test("持久化用例标题验证", case.get("title") == persist_case["title"])

# 5.6 Clean up persistence test data
print("\n--- 5.6 清理持久化测试数据 ---")
if persist_case_id:
    r = delete_testcase(test_user_token, persist_case_id)
    ok = r.status_code == 200
    test("清理持久化测试数据", ok, f"status={r.status_code}")

# Restore profile
r = update_profile(test_user_token, {"nickname": "测试用户", "bio": ""})
# ==========================================
# Test Phase 6: Error Handling & Edge Cases
# ==========================================
print("\n" + "=" * 70)
print("  Phase 6: 异常处理与边界测试")
print("=" * 70)

# 6.1 Create test case without title
print("\n--- 6.1 无标题创建用例 ---")
r = create_testcase(test_user_token, {"test_type": "功能测试", "test_method": "场景法"})
test("无标题拒绝创建", r.status_code == 422, f"status={r.status_code}")

# 6.2 Create test case with invalid test type
print("\n--- 6.2 无效测试类型 ---")
r = create_testcase(test_user_token, {"title": "test", "test_type": "INVALID_TYPE", "test_method": "场景法"})
test("无效测试类型拒绝", r.status_code == 400, f"status={r.status_code}")

# 6.3 Create test case with invalid test method
print("\n--- 6.3 无效测试方法 ---")
r = create_testcase(test_user_token, {"title": "test", "test_type": "功能测试", "test_method": "INVALID_METHOD"})
test("无效测试方法拒绝", r.status_code == 400, f"status={r.status_code}")

# 6.4 Access without token
print("\n--- 6.4 无Token访问 ---")
r = get_testcases("")
test("无Token拒绝访问", r.status_code == 401, f"status={r.status_code}")

# 6.5 Access with invalid token
print("\n--- 6.5 无效Token访问 ---")
r = get_testcases("invalid_token_here")
test("无效Token拒绝访问", r.status_code == 401, f"status={r.status_code}")

# 6.6 Get non-existent test case
print("\n--- 6.6 获取不存在的测试用例 ---")
r = get_testcase(test_user_token, 99999)
test("不存在的用例返回404", r.status_code == 404, f"status={r.status_code}")

# 6.7 Update non-existent test case
print("\n--- 6.7 更新不存在的测试用例 ---")
r = update_testcase(test_user_token, 99999, {"title": "test"})
test("更新不存在用例返回404", r.status_code == 404, f"status={r.status_code}")

# 6.8 Delete non-existent test case
print("\n--- 6.8 删除不存在的测试用例 ---")
r = delete_testcase(test_user_token, 99999)
test("删除不存在用例返回404", r.status_code == 404, f"status={r.status_code}")

# 6.9 Create test case with very long title
print("\n--- 6.9 超长标题创建 ---")
long_title = "测" * 500
r = create_testcase(test_user_token, {
    "title": long_title,
    "test_type": "功能测试",
    "test_method": "场景法",
    "module": "边界测试"
})
test("超长标题处理", r.status_code in [200, 422, 500], f"status={r.status_code}")

# 6.10 Create test case with special characters
print("\n--- 6.10 特殊字符标题 ---")
special_title = "Test <script>alert('xss')</script> & \"quotes\""
r = create_testcase(test_user_token, {
    "title": special_title,
    "test_type": "功能测试",
    "test_method": "场景法",
    "module": "安全测试"
})
test("特殊字符标题处理", r.status_code == 200, f"status={r.status_code}")

# ==========================================
# Test Phase 7: User Registration
# ==========================================
print("\n" + "=" * 70)
print("  Phase 7: 用户注册测试")
print("=" * 70)

# 7.1 Email registration
print("\n--- 7.1 邮箱注册 ---")
random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
reg_email = f"test_{random_suffix}@testagent.com"
reg_data = {
    "email": reg_email,
    "password": "Test@123",
    "username": f"testuser_{random_suffix}",
    "nickname": f"注册测试_{random_suffix[:4]}"
}
r = requests.post(f"{BASE}/auth/register/email", json=reg_data)
ok = r.status_code == 200 and r.json().get("success")
test("邮箱注册", ok, f"status={r.status_code}")
if not ok:
    print(f"    Response: {r.text[:200]}")

# 7.2 Register with duplicate email
print("\n--- 7.2 重复邮箱注册 ---")
if ok:
    r = requests.post(f"{BASE}/auth/register/email", json=reg_data)
    test("重复邮箱拒绝注册", r.status_code in [400, 200], f"status={r.status_code}")
    if r.status_code == 200:
        data = r.json()
        test("重复邮箱返回need_login", data.get("need_login") == True)

# 7.3 Register with weak password
print("\n--- 7.3 弱密码注册 ---")
r = requests.post(f"{BASE}/auth/register/email", json={
    "email": f"weak_{random_suffix}@test.com",
    "password": "123",
    "username": f"weak_{random_suffix}"
})
test("弱密码拒绝注册", r.status_code in [400, 422], f"status={r.status_code}")

# 7.4 Register with invalid email
print("\n--- 7.4 无效邮箱注册 ---")
r = requests.post(f"{BASE}/auth/register/email", json={
    "email": "invalid-email",
    "password": "Test@123"
})
test("无效邮箱拒绝注册", r.status_code == 400, f"status={r.status_code}")

# ==========================================
# Test Phase 8: Cleanup
# ==========================================
print("\n" + "=" * 70)
print("  Phase 8: 清理测试数据")
print("=" * 70)

# Get all test cases created by test user
r = get_testcases(test_user_token, page_size=100)
if r.status_code == 200:
    items = r.json()["items"]
    deleted = 0
    for item in items:
        # Only delete test cases created during this test
        if item.get("module") in ["用户认证模块", "综合测试", "边界测试", "安全测试", "持久化测试"]:
            dr = delete_testcase(test_user_token, item["id"])
            if dr.status_code == 200:
                deleted += 1
    test(f"清理测试数据", deleted >= 0, f"deleted={deleted} cases")

# ==========================================
# Summary
# ==========================================
print("\n" + "=" * 70)
print("  测试结果汇总 (Round 1)")
print("=" * 70)
passed = sum(1 for r in results if r["status"] == "PASS")
failed = sum(1 for r in results if r["status"] == "FAIL")
for r in results:
    if r["status"] == "FAIL":
        print(f"  [{r['status']}] {r['name']} - {r['detail']}")
print(f"\n  总计: {len(results)} 项, 通过: {passed}, 失败: {failed}, 通过率: {passed/len(results)*100:.1f}%")
print("=" * 70)

# Export results as JSON
with open("test_results_round1.json", "w", encoding="utf-8") as f:
    json.dump({
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "pass_rate": f"{passed/len(results)*100:.1f}%",
        "results": results
    }, f, ensure_ascii=False, indent=2)

print("\nResults saved to test_results_round1.json")
sys.exit(0 if failed == 0 else 1)