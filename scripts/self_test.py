"""Self-test script for ReqTestAutoAgent"""
import requests, json, sys, os

BASE = "http://localhost:8000/api/v1"
results = []

def test(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    results.append({"name": name, "status": status, "detail": detail})
    print(f"  [{status}] {name} {detail}")

def login(username, password):
    res = requests.post(f"{BASE}/auth/login", json={"username": username, "password": password})
    return res

def get_me(token):
    res = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {token}"})
    return res

def update_profile(token, data):
    res = requests.put(f"{BASE}/auth/me", json=data, headers={"Authorization": f"Bearer {token}"})
    return res

def upload_and_parse(token, text):
    """Upload requirement text"""
    res = requests.post(f"{BASE}/requirements/parse", json={"text": text}, headers={"Authorization": f"Bearer {token}"})
    return res

def generate_cases(token, text):
    """Generate test cases from text"""
    res = requests.post(f"{BASE}/testcases/generate", json={"requirement_text": text, "test_types": ["功能测试"]}, headers={"Authorization": f"Bearer {token}"})
    return res

print("=" * 60)
print("ReqTestAutoAgent 完整功能自测")
print("=" * 60)

# ==== Test 1: Login with all test accounts ====
print("\n--- Test 1: 测试账号登录验证 ---")
# 账号口令统一从环境变量读取，禁止硬编码
ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    print("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")

test_accounts = [(ADMIN_USER, ADMIN_PASSWORD)]
for _username in ["test", "tester1", "tester2", "devlead", "pmuser", "ops"]:
    _env_key = f"INIT_PASSWORD_{_username.upper()}"
    _password = os.environ.get(_env_key, "")
    if _password:
        test_accounts.append((_username, _password))
    else:
        print(f"  [SKIP] 未设置环境变量 {_env_key}，跳过账号 {_username}")
tokens = {}
for username, password in test_accounts:
    r = login(username, password)
    ok = r.status_code == 200 and r.json().get("success")
    test(f"登录 {username}", ok, f"status={r.status_code}")
    if ok:
        tokens[username] = r.json().get("data", {}).get("token", "")
    else:
        print(f"    Response: {r.text[:200]}")

# ==== Test 2: Wrong password ====
print("\n--- Test 2: 错误密码登录 ---")
r = login("admin", "wrongpw")
test("错误密码拒绝登录", r.status_code == 401, f"status={r.status_code}")

# ==== Test 3: Get current user info ====
print("\n--- Test 3: 获取当前用户信息 ---")
if tokens.get("test"):
    r = get_me(tokens["test"])
    ok = r.status_code == 200 and r.json().get("success")
    test("获取个人信息", ok, f"status={r.status_code}")
    if ok:
        user = r.json().get("data", {})
        print(f"    User: {user.get('username')}, nickname={user.get('nickname')}, role={user.get('role')}")

# ==== Test 4: Update profile ====
print("\n--- Test 4: 更新个人信息 ---")
if tokens.get("test"):
    r = update_profile(tokens["test"], {"nickname": "测试员更新", "department": "测试部V2"})
    ok = r.status_code == 200 and r.json().get("success")
    test("更新昵称和部门", ok, f"status={r.status_code}")
    if ok:
        data = r.json().get("data", {})
        print(f"    Updated: nickname={data.get('nickname')}, department={data.get('department')}")
    else:
        print(f"    Response: {r.text[:200]}")

# ==== Test 5: Revert profile ====
print("\n--- Test 5: 还原个人信息 ---")
if tokens.get("test"):
    r = update_profile(tokens["test"], {"nickname": "测试用户", "department": "测试部"})
    ok = r.status_code == 200
    test("还原昵称和部门", ok, f"status={r.status_code}")

# ==== Test 6: Upload requirement ====
print("\n--- Test 6: 上传需求文档 ---")
req_text = """# 用户登录功能测试需求
## 功能概述
实现用户通过用户名和密码登录系统，登录成功后跳转到主页面。

## 前置条件
1. 用户已注册
2. 系统运行正常

## 测试场景
1. 正常登录：输入正确的用户名和密码
2. 错误密码：输入正确用户名但错误密码
3. 空用户名：不输入用户名
4. 空密码：不输入密码
5. 特殊字符：用户名包含特殊字符"""

if tokens.get("test"):
    r = upload_and_parse(tokens["test"], req_text)
    ok = r.status_code == 200
    test("上传需求文本", ok, f"status={r.status_code}")
    if ok:
        req_id = r.json().get("data", {}).get("requirement_id", "")
        print(f"    Requirement ID: {req_id}")
    else:
        print(f"    Response: {r.text[:200]}")

# ==== Test 7: Generate test cases ====
print("\n--- Test 7: 生成测试用例 ---")
if tokens.get("test"):
    r = generate_cases(tokens["test"], req_text)
    ok = r.status_code == 200
    test("生成测试用例", ok, f"status={r.status_code}")
    if ok:
        data = r.json().get("data", {})
        cases = data.get("test_cases", [])
        print(f"    Generated {len(cases)} test cases")
        for i, c in enumerate(cases[:3]):
            print(f"    [{i+1}] {c.get('title', 'N/A')}")
    else:
        print(f"    Response: {r.text[:200]}")

# ==== Summary ====
print("\n" + "=" * 60)
print("测试结果汇总")
print("=" * 60)
passed = sum(1 for r in results if r["status"] == "PASS")
failed = sum(1 for r in results if r["status"] == "FAIL")
for r in results:
    print(f"  [{r['status']}] {r['name']}")
print(f"\n总计: {len(results)} 项, 通过: {passed}, 失败: {failed}")
print("=" * 60)

sys.exit(0 if failed == 0 else 1)