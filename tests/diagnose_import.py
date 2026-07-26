"""诊断导入流程：模拟前端完整导入链路，定位用例库不显示的根本原因"""
import json
import sys
import requests

BASE = "http://localhost:8000/api/v1"
SESSION = requests.Session()

def log(msg, *args):
    print(f"[{msg}]", *args)

def check(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(f"  {status} - {name}{' ' + detail if detail else ''}")
    return ok

# ====== Step 1: 登录 ======
log("1. 登录")
r = SESSION.post(f"{BASE}/auth/login", json={"username": "admin", "password": "admin123"})
check("登录成功", r.status_code == 200, f"status={r.status_code}")
if r.status_code != 200:
    print(f"   响应: {r.text}")
    sys.exit(1)
token = r.json().get("data", {}).get("token", "")
SESSION.headers["Authorization"] = f"Bearer {token}"

# ====== Step 2: 模拟前端 executeImport 发送的数据格式 ======
log("2. 模拟前端导入请求（完全复制 GenerateTest.vue executeImport 的数据格式）")

test_project = "diagnose_import_project"
test_cases = [
    {
        "test_id": "DIAG-FUNC-001",
        "title": "登录功能测试-正常登录",
        "module": "登录模块",
        "priority": "P0",
        "test_type": "功能测试",
        "project_id": test_project,
        "preconditions": "用户已注册且账号状态正常",
        "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和密码\n3. 点击登录按钮",
        "test_data": '{"username": "admin", "password": "admin123"}',
        "expected_result": "登录成功，跳转到首页",
        "test_method": "场景法",
        "description": "验证正常登录流程"
    },
    {
        "test_id": "DIAG-FUNC-002",
        "title": "登录功能测试-错误密码",
        "module": "登录模块",
        "priority": "P1",
        "test_type": "功能测试",
        "project_id": test_project,
        "preconditions": "用户已注册",
        "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和错误密码\n3. 点击登录按钮",
        "test_data": '{"username": "admin", "password": "wrong"}',
        "expected_result": "提示密码错误，不跳转",
        "test_method": "错误推测法",
        "description": "验证错误密码场景"
    },
    {
        "test_id": "DIAG-STRESS-001",
        "title": "压力测试-并发登录",
        "module": "登录模块",
        "priority": "P2",
        "test_type": "压力测试",
        "project_id": test_project,
        "preconditions": "系统正常运行",
        "test_steps": "1. 模拟100并发用户同时登录\n2. 记录响应时间\n3. 检查系统状态",
        "test_data": "",
        "expected_result": "系统正常响应，无崩溃",
        "test_method": "场景法",
        "description": "验证并发登录性能"
    }
]

# 模拟前端发送格式：{ cases: [...] }
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": test_cases})
check("batch创建返回200", r.status_code == 200, f"status={r.status_code}")

resp = r.json()
print(f"  完整响应: {json.dumps(resp, ensure_ascii=False, indent=2)[:500]}")

if r.status_code == 200:
    created = resp.get("created", [])
    check("有created字段", len(created) > 0, f"count={len(created)}")
    for c in created:
        print(f"  已创建: id={c.get('id')}, test_id={c.get('test_id')}, title={c.get('title')}")
else:
    print(f"  错误详情: {resp}")

# ====== Step 3: 查询用例库（模拟 TestCases.vue loadFromBackendIfNeeded） ======
log("3. 模拟 TestCases.vue 查询用例库")

# 3a: 按 project_id 查询
r = SESSION.get(f"{BASE}/testcases/library", params={"project_id": test_project, "page_size": 100})
check("按project_id查询成功", r.status_code == 200, f"status={r.status_code}")
if r.status_code == 200:
    data = r.json()
    items = data.get("items", [])
    total = data.get("total", 0)
    print(f"  total={total}, items_count={len(items)}")
    for item in items:
        print(f"  用例: id={item.get('id')}, test_id={item.get('test_id')}, title={item.get('title')}")

# 3b: 无 project_id 查询（所有用户用例）
r = SESSION.get(f"{BASE}/testcases/library", params={"page_size": 100})
check("无project_id查询成功", r.status_code == 200, f"status={r.status_code}")
if r.status_code == 200:
    data = r.json()
    items = data.get("items", [])
    total = data.get("total", 0)
    print(f"  total={total}, items_count={len(items)}")
    # 检查是否包含我们刚导入的用例
    imported_ids = {"DIAG-FUNC-001", "DIAG-FUNC-002", "DIAG-STRESS-001"}
    found_ids = {item.get("test_id") for item in items}
    missing = imported_ids - found_ids
    if missing:
        print(f"  *** 缺失用例: {missing} ***")
        check("所有导入用例可见", False, f"缺失: {missing}")
    else:
        check("所有导入用例可见", True)

# ====== Step 4: 验证数据库直查 ======
log("4. 数据库直查验证")
import sqlite3, os
try:
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'test_agent.db')
    conn = sqlite3.connect(db_path)
    with conn:
        cur = conn.execute("SELECT id, test_id, title, project_id, user_id FROM test_cases WHERE test_id LIKE ?", ("DIAG-%",))
        rows = cur.fetchall()
        print(f"  数据库中找到 {len(rows)} 条记录:")
        for row in rows:
            print(f"    id={row[0]}, test_id={row[1]}, title={row[2]}, project_id={row[3]}, user_id={row[4]}")
    conn.close()
except Exception as e:
    print(f"  数据库查询失败: {e}")

# ====== Step 5: 清理测试数据 ======
log("5. 清理测试数据")
r = SESSION.delete(f"{BASE}/testcases/library", params={"test_ids": "DIAG-FUNC-001,DIAG-FUNC-002,DIAG-STRESS-001"})
print(f"  清理结果: status={r.status_code}")

log("=== 诊断完成 ===")