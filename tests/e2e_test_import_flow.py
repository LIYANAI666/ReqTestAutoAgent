"""
端到端回归测试：导入测试用例同步到用例库
验证：
1. 前端格式数据（test_steps字符串）能否正确写入数据库
2. 导入后能否在用例库中查询到
3. 字段归一化是否正确（preconditions→list, steps→list, test_data→dict）
"""
import json
import requests
import sys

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

def cleanup_all(session, prefix="e2e-import-"):
    """清理所有以指定前缀开头的测试数据"""
    r = session.get(f"{BASE}/testcases/library", params={"page_size": 100})
    if r.status_code != 200:
        return
    items = r.json().get("items", [])
    for item in items:
        tid = item.get("test_id", "")
        if tid.startswith(prefix):
            did = item["id"]
            session.delete(f"{BASE}/testcases/library/{did}/hard")

# ============================================================
# 1. 登录
# ============================================================
print("=" * 60)
print("1. 登录")
print("=" * 60)
session = requests.Session()
r = session.post(f"{BASE}/auth/login", json={"username": "admin", "password": "admin123"})
check("登录成功", r.status_code == 200, f"status={r.status_code}")
token = r.json().get("data", {}).get("token", "")
check("获取Token", bool(token), f"token={'empty' if not token else token[:20]}...")
session.headers.update({"Authorization": f"Bearer {token}"})

# 清理旧测试数据
cleanup_all(session)
print("  [INFO] 已清理旧测试数据")

# ============================================================
# 2. 模拟前端导入：发送前端格式的数据
# 前端发送格式：test_steps为字符串，preconditions为字符串，test_data为字符串
# ============================================================
print("\n" + "=" * 60)
print("2. 模拟前端批量导入（前端字段格式）")
print("=" * 60)

frontend_batch = {
    "cases": [
        {
            "test_id": "e2e-import-001",
            "title": "E2E测试-登录功能正向流程",
            "module": "基础组件/登录",
            "priority": "P0",
            "test_type": "功能测试",
            "project_id": "e2e_test_project",
            "preconditions": "已注册测试账号，账号状态正常",
            "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和密码\n3. 点击登录按钮\n4. 验证登录成功",
            "test_data": "用户名: test_user, 密码: test123456",
            "expected_result": "用户成功登录，跳转到首页，显示用户名",
            "test_method": "黑盒测试",
            "description": "验证登录功能的基本正向流程"
        },
        {
            "test_id": "e2e-import-002",
            "title": "E2E测试-登录异常流程",
            "module": "基础组件/登录",
            "priority": "P1",
            "test_type": "功能测试",
            "project_id": "e2e_test_project",
            "preconditions": "系统正常运行",
            "test_steps": "1. 打开登录页面\n2. 输入错误密码\n3. 点击登录按钮",
            "test_data": "用户名: test_user, 密码: wrong_password",
            "expected_result": "登录失败，提示用户名或密码错误",
            "test_method": "边界值分析",
            "description": "验证登录功能的异常处理流程"
        },
        {
            "test_id": "e2e-import-003",
            "title": "E2E测试-UI界面验证",
            "module": "UI组件",
            "priority": "P2",
            "test_type": "UI测试",
            "project_id": "e2e_test_project",
            "preconditions": "已登录系统",
            "test_steps": "1. 进入首页\n2. 检查导航栏显示\n3. 检查菜单项",
            "test_data": "浏览器: Chrome 120",
            "expected_result": "所有UI元素正确显示，无错位或缺失",
            "test_method": "场景法",
            "description": "验证UI界面的基本元素显示"
        }
    ]
}

r = session.post(f"{BASE}/testcases/library/batch", json=frontend_batch)
check("批量创建状态码200", r.status_code == 200, f"status={r.status_code}")
result = r.json()
check("创建成功", result.get("success", False), f"result={json.dumps(result, ensure_ascii=False)[:200]}")
check("创建数量正确", result.get("created_count", 0) == 3, f"created_count={result.get('created_count')}")
created_list = result.get("created", [])
check("返回created列表", len(created_list) == 3, f"len={len(created_list)}")

# 记录创建的ID
created_ids = {c["test_id"]: c["id"] for c in created_list}
print(f"  [INFO] 创建ID映射: {json.dumps(created_ids)}")

# ============================================================
# 3. 验证数据库写入：关键字段归一化是否正确
# ============================================================
print("\n" + "=" * 60)
print("3. 验证数据库写入（字段归一化）")
print("=" * 60)

# 获取单个用例详情
case1_id = created_ids.get("e2e-import-001")
r = session.get(f"{BASE}/testcases/library/{case1_id}")
check("获取用例详情", r.status_code == 200, f"status={r.status_code}")

case_detail = r.json()
print(f"  [INFO] 用例详情: {json.dumps(case_detail, ensure_ascii=False, indent=2)}")

# 验证 steps 字段：前端发送 test_steps 字符串，应归一化为 steps 列表
steps = case_detail.get("steps")
check("steps是列表", isinstance(steps, list), f"type={type(steps).__name__}, value={steps}")
check("steps非空", len(steps) > 0 if steps else False, f"len={len(steps) if steps else 0}")
if steps:
    check("steps包含步骤1", "打开登录页面" in steps[0], f"steps[0]={steps[0]}")

# 验证 preconditions 字段
preconds = case_detail.get("preconditions")
check("preconditions是列表", isinstance(preconds, list), f"type={type(preconds).__name__}, value={preconds}")
if preconds:
    check("preconditions正确", "已注册测试账号" in preconds[0], f"preconds[0]={preconds[0]}")

# 验证 test_data 字段
test_data = case_detail.get("test_data")
check("test_data非空", test_data is not None, f"value={test_data}")

# 验证 test_id 字段
check("test_id正确", case_detail.get("test_id") == "e2e-import-001", f"test_id={case_detail.get('test_id')}")

# 验证 project_id
check("project_id正确", case_detail.get("project_id") == "e2e_test_project", f"project_id={case_detail.get('project_id')}")

# 验证 title
check("title正确", case_detail.get("title") == "E2E测试-登录功能正向流程", f"title={case_detail.get('title')}")

# ============================================================
# 4. 验证用例库查询：无project_id过滤
# ============================================================
print("\n" + "=" * 60)
print("4. 验证用例库查询")
print("=" * 60)

# 4a. 无project_id过滤，加载所有用例
r = session.get(f"{BASE}/testcases/library", params={"page_size": 100})
check("无project_id查询成功", r.status_code == 200, f"status={r.status_code}")
all_items = r.json().get("items", [])
check("总用例数>0", len(all_items) > 0, f"total={len(all_items)}")

# 查找刚导入的用例
found_ids = [item["test_id"] for item in all_items if item["test_id"].startswith("e2e-import-")]
check("找到3个导入用例", len(found_ids) == 3, f"found={found_ids}")

# 4b. 按project_id过滤
r = session.get(f"{BASE}/testcases/library", params={"project_id": "e2e_test_project", "page_size": 100})
check("按project_id查询成功", r.status_code == 200, f"status={r.status_code}")
project_items = r.json().get("items", [])
check("项目用例数=3", len(project_items) == 3, f"count={len(project_items)}")

# 4c. 按其他project_id查询（应返回空）
r = session.get(f"{BASE}/testcases/library", params={"project_id": "nonexistent_project", "page_size": 100})
check("不存在项目返回空", r.status_code == 200, f"status={r.status_code}")
empty_items = r.json().get("items", [])
check("空项目用例数=0", len(empty_items) == 0, f"count={len(empty_items)}")

# ============================================================
# 5. 验证历史记录
# ============================================================
print("\n" + "=" * 60)
print("5. 验证历史记录")
print("=" * 60)

r = session.get(f"{BASE}/testcases/library/{case1_id}/history")
check("历史记录查询成功", r.status_code == 200, f"status={r.status_code}")
history = r.json()
# 历史记录可能是数组或 { audits: [...] }
audits = history if isinstance(history, list) else history.get("audits", [])
check("有创建记录", len(audits) > 0, f"audits_count={len(audits)}")

# ============================================================
# 6. 清理测试数据
# ============================================================
print("\n" + "=" * 60)
print("6. 清理测试数据")
print("=" * 60)

cleanup_all(session)
r = session.get(f"{BASE}/testcases/library", params={"page_size": 100})
remaining = [item["test_id"] for item in r.json().get("items", []) if item["test_id"].startswith("e2e-import-")]
check("清理完成", len(remaining) == 0, f"remaining={remaining}")

# ============================================================
# 结果汇总
# ============================================================
print("\n" + "=" * 60)
total = PASS + FAIL
print(f"测试结果: {PASS}/{total} 通过, {FAIL}/{total} 失败")
if FAIL > 0:
    print("=== 存在失败用例，请检查上述 [FAIL] 项 ===")
    sys.exit(1)
else:
    print("=== 全部测试通过 ===")