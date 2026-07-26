"""简化的端到端测试：登录→创建项目→保存用例→验证数据持久化"""
import requests, time, sqlite3, os

BASE_URL = "http://localhost:8000/api/v1"
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'test_agent.db')

def step(name):
    print(f"\n{'='*60}")
    print(f"  {name}")
    print(f"{'='*60}")

def api(method, path, token=None, **kwargs):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    headers["Content-Type"] = "application/json"
    return requests.request(method, f"{BASE_URL}{path}", headers=headers, **kwargs)

# ============================================
step("1. 登录")
resp = api("POST", "/auth/login", json={"username": "admin", "password": "admin123"})
assert resp.status_code == 200, f"Login failed: {resp.text}"
token = resp.json()["data"]["token"]
print(f"  登录成功: admin (token: {token[:20]}...)")
time.sleep(0.5)

# ============================================
step("2. 创建项目")
resp = api("POST", "/projects", token=token, json={
    "name": "电商系统功能测试",
    "description": "电商系统核心功能测试项目"
})
assert resp.status_code in [200, 201], f"Create project failed: {resp.text}"
project = resp.json()
print(f"  项目创建成功: {project['project_id']} - {project['name']}")
time.sleep(0.5)

# ============================================
step("3. 获取项目列表")
resp = api("GET", "/projects", token=token)
assert resp.status_code == 200, f"List projects failed: {resp.text}"
data = resp.json()
print(f"  项目总数: {data['total']}")
for p in data["items"]:
    print(f"    - {p['project_id']}: {p['name']} (用户: {p['user_id']})")
time.sleep(0.5)

# ============================================
step("4. 创建测试用例")
test_cases = [
    {
        "test_id": "func-001", "title": "用户登录-正向流程",
        "module": "用户管理", "priority": "P0", "test_type": "功能测试",
        "project_id": project["project_id"],
        "preconditions": "已注册用户账号",
        "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和密码\n3. 点击登录按钮",
        "test_data": "用户名: admin, 密码: admin123",
        "expected_result": "登录成功，跳转到首页",
        "test_method": "场景法",
        "description": "验证用户使用正确的用户名和密码可以成功登录"
    },
    {
        "test_id": "func-002", "title": "用户登录-密码错误",
        "module": "用户管理", "priority": "P1", "test_type": "功能测试",
        "project_id": project["project_id"],
        "preconditions": "已注册用户账号",
        "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和错误的密码\n3. 点击登录按钮",
        "test_data": "用户名: admin, 密码: wrongpass",
        "expected_result": "登录失败，提示密码错误",
        "test_method": "等价类划分",
        "description": "验证用户使用错误密码时无法登录并收到提示"
    },
    {
        "test_id": "func-003", "title": "商品搜索-关键词搜索",
        "module": "商品管理", "priority": "P0", "test_type": "功能测试",
        "project_id": project["project_id"],
        "preconditions": "商品数据已加载",
        "test_steps": "1. 进入商品搜索页\n2. 输入关键词\n3. 点击搜索\n4. 验证搜索结果",
        "test_data": "关键词: 手机",
        "expected_result": "显示包含关键词的商品列表",
        "test_method": "场景法",
        "description": "验证商品搜索功能能正确返回匹配结果"
    }
]

for tc in test_cases:
    resp = api("POST", "/testcases/library", token=token, json=tc)
    status = resp.status_code
    if status in [200, 201]:
        created = resp.json()
        print(f"  OK: {tc['test_id']} - {tc['title']} (ID: {created.get('id', 'N/A')})")
    else:
        print(f"  FAIL: {tc['test_id']} - Status: {status}, Response: {resp.text[:200]}")
    time.sleep(0.5)

# ============================================
step("5. 查询用例库（按项目过滤）")
time.sleep(0.5)
resp = api("GET", f"/testcases/library?project_id={project['project_id']}", token=token)
assert resp.status_code == 200, f"Query library failed: {resp.text}"
data = resp.json()
items = data.get("items", data.get("results", []))
print(f"  用例总数: {len(items)}")
for item in items:
    print(f"    - {item.get('test_id', 'N/A')}: {item.get('title', 'N/A')} [{item.get('priority', 'N/A')}]")

# ============================================
step("6. 验证数据库持久化")
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT project_id, name, user_id, status FROM projects WHERE user_id = 'U-8E11AF92'")
projects = c.fetchall()
print(f"  projects表记录数 (admin): {len(projects)}")
for p in projects:
    print(f"    {p[0]}: {p[1]} (用户: {p[2]}, 状态: {p[3]})")
c.execute("SELECT test_id, title, module, priority, project_id, user_id FROM test_cases WHERE user_id = 'U-8E11AF92'")
cases = c.fetchall()
print(f"  test_cases表记录数 (admin): {len(cases)}")
for tc in cases:
    print(f"    {tc[0]}: {tc[1]} [{tc[2]}, {tc[3]}] -> 项目: {tc[4]}")
conn.close()

# ============================================
step("7. 重新登录后验证数据持久化")
time.sleep(0.5)
resp = api("POST", "/auth/login", json={"username": "admin", "password": "admin123"})
assert resp.status_code == 200, f"Re-login failed: {resp.text}"
token2 = resp.json()["data"]["token"]
print("  重新登录成功")

resp = api("GET", "/projects", token=token2)
assert resp.status_code == 200, f"List projects after re-login failed: {resp.text}"
data = resp.json()
print(f"  重新登录后项目数: {data['total']}")
for p in data["items"]:
    print(f"    - {p['project_id']}: {p['name']}")

time.sleep(0.5)
resp = api("GET", f"/testcases/library?project_id={project['project_id']}", token=token2)
assert resp.status_code == 200, f"Query library after re-login failed: {resp.text}"
data = resp.json()
items = data.get("items", data.get("results", []))
print(f"  重新登录后用例数: {len(items)}")

# ============================================
step("8. 验证用户隔离")
time.sleep(0.5)
resp = api("POST", "/auth/login", json={"username": "test", "password": "test123"})
assert resp.status_code == 200, f"Test user login failed: {resp.text}"
test_token = resp.json()["data"]["token"]
print("  test用户登录成功")

resp = api("GET", "/projects", token=test_token)
assert resp.status_code == 200, f"List projects for test user failed: {resp.text}"
data = resp.json()
print(f"  test用户项目数: {data['total']}")
if data['total'] == 0:
    print("  PASS: 用户隔离验证通过 - test用户看不到admin的项目")
else:
    print(f"  WARN: test用户看到了 {data['total']} 个项目")

resp = api("GET", "/testcases/library", token=test_token)
assert resp.status_code == 200, f"Query library for test user failed: {resp.text}"
data = resp.json()
items = data.get("items", data.get("results", []))
admin_items = [i for i in items if i.get('user_id') == 'U-8E11AF92']
print(f"  test用户看到的用例数: {len(items)}")
if len(admin_items) == 0:
    print("  PASS: 用户隔离验证通过 - test用户看不到admin的测试用例")
else:
    print(f"  FAIL: test用户看到了admin的用例! ({len(admin_items)}条)")

print("\n" + "="*60)
print("  端到端测试完成!")
print("="*60)