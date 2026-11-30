"""API端到端测试：验证导入流程和字段归一化"""
import os

import requests
import json

# 登录账号从环境变量读取，禁止硬编码
ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not ADMIN_USER or not ADMIN_PASSWORD:
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")

BASE = "http://localhost:8000/api/v1"

# 1. 登录
print("=== 1. 登录 ===")
r = requests.post(f"{BASE}/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PASSWORD})
print(f"状态码: {r.status_code}")
token_data = r.json()
token = token_data.get("data", {}).get("token", "")
print(f"Token: {token[:30]}...")

headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

# 2. 测试批量创建（前端格式：test_steps字符串）
print("\n=== 2. 批量创建测试用例（前端格式） ===")
batch_data = {
    "cases": [
        {
            "test_id": "test-api-001",
            "title": "API测试-登录正向流程",
            "module": "基础组件",
            "priority": "P0",
            "test_type": "功能测试",
            "project_id": "test_project_api",
            "preconditions": "已注册测试账号",
            "test_steps": "1. 打开登录页面\n2. 输入用户名密码\n3. 点击登录按钮",
            "test_data": "用户名: 已配置账号, 密码: 已配置口令",
            "expected_result": "登录成功，跳转到首页",
            "test_method": "黑盒测试",
            "description": "验证登录功能的正向流程"
        }
    ]
}
r = requests.post(f"{BASE}/testcases/library/batch", json=batch_data, headers=headers)
print(f"状态码: {r.status_code}")
result = r.json()
print(f"创建结果: {json.dumps(result, ensure_ascii=False, indent=2)[:500]}")

# 3. 验证数据已保存（无project_id过滤，加载所有用例）
print("\n=== 3. 加载所有用例（无project_id过滤） ===")
r = requests.get(f"{BASE}/testcases/library", params={"page_size": 100}, headers=headers)
print(f"状态码: {r.status_code}")
items = r.json().get("items", [])
print(f"用例总数: {len(items)}")
if items:
    # 找到刚创建的用例
    for item in items:
        if item.get("test_id") == "test-api-001":
            print(f"找到用例: {item['test_id']} - {item['title']}")
            print(f"  steps: {item.get('steps')}")
            print(f"  preconditions: {item.get('preconditions')}")
            print(f"  test_data: {item.get('test_data')}")
            break

# 4. 按项目过滤加载
print("\n=== 4. 按项目过滤 ===")
r = requests.get(f"{BASE}/testcases/library", params={"project_id": "test_project_api", "page_size": 100}, headers=headers)
print(f"状态码: {r.status_code}")
items = r.json().get("items", [])
print(f"该项目的用例数: {len(items)}")

# 5. 清理测试数据
print("\n=== 5. 清理测试数据 ===")
r = requests.get(f"{BASE}/testcases/library", params={"page_size": 100}, headers=headers)
for item in r.json().get("items", []):
    if item.get("test_id", "").startswith("test-api-"):
        did = item["id"]
        r2 = requests.delete(f"{BASE}/testcases/library/{did}/hard", headers=headers)
        print(f"删除 {item['test_id']}: {r2.status_code}")

print("\n=== 全部测试完成 ===")