"""测试API端点"""
import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

# 1. 登录
print("=" * 60)
print("1. 登录测试")
login_data = {"username": "admin", "password": "admin123"}
try:
    r = requests.post(f"{BASE_URL}/auth/login", json=login_data)
    print(f"   状态码: {r.status_code}")
    print(f"   响应: {json.dumps(r.json(), ensure_ascii=False, indent=2)}")
    token_data = r.json()
    if r.status_code == 200 and token_data.get("success"):
        token = token_data.get("data", {}).get("token", "")
        print(f"   Token获取成功: {token[:30]}...")
    else:
        token = None
except Exception as e:
    print(f"   错误: {e}")
    token = None

# 2. 获取项目列表
print("\n" + "=" * 60)
print("2. 项目列表测试")
headers = {}
if token:
    headers["Authorization"] = f"Bearer {token}"
try:
    r = requests.get(f"{BASE_URL}/projects", headers=headers)
    print(f"   状态码: {r.status_code}")
    data = r.json()
    print(f"   响应: {json.dumps(data, ensure_ascii=False, indent=2)}")
except Exception as e:
    print(f"   错误: {e}")

# 3. 获取测试用例库
print("\n" + "=" * 60)
print("3. 测试用例库测试")
try:
    r = requests.get(f"{BASE_URL}/testcases/library", params={"page": 1, "page_size": 10}, headers=headers)
    print(f"   状态码: {r.status_code}")
    data = r.json()
    print(f"   响应: {json.dumps(data, ensure_ascii=False, indent=2)}")
except Exception as e:
    print(f"   错误: {e}")

# 4. 创建测试用例
print("\n" + "=" * 60)
print("4. 创建测试用例测试")
test_case = {
    "title": "用户注册-正向流程",
    "test_type": "功能测试",
    "test_method": "场景法",
    "project_id": "PRJ-3DAD12BF",
    "module": "用户管理",
    "priority": "P0",
    "preconditions": "已准备好注册信息",
    "test_steps": "1. 打开注册页面\n2. 填写用户名和密码\n3. 点击注册按钮",
    "test_data": {"username": "newuser", "password": "Test@123"},
    "expected_result": "注册成功，跳转到登录页"
}
try:
    r = requests.post(f"{BASE_URL}/testcases/library", json=test_case, headers=headers)
    print(f"   状态码: {r.status_code}")
    data = r.json()
    print(f"   响应: {json.dumps(data, ensure_ascii=False, indent=2)}")
except Exception as e:
    print(f"   错误: {e}")

print("\n" + "=" * 60)
print("API测试完成!")