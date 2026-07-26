"""诊断脚本：检查API响应格式"""
import requests, json

s = requests.Session()
r = s.post("http://localhost:8000/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
token = r.json()["data"]["token"]
s.headers.update({"Authorization": f"Bearer {token}"})

# 1. 批量创建
print("=" * 50)
print("1. 批量创建")
batch = {"cases": [{
    "test_id": "diag-001",
    "title": "诊断测试",
    "module": "test",
    "priority": "P2",
    "test_type": "功能测试",
    "project_id": "diag_proj",
    "test_steps": "1. step1\n2. step2",
    "test_data": "data1",
    "expected_result": "ok",
    "test_method": "黑盒测试",
    "description": "diag",
    "preconditions": "precond"
}]}
r = s.post("http://localhost:8000/api/v1/testcases/library/batch", json=batch)
print(f"Status: {r.status_code}")
resp = r.json()
print(f"Keys: {list(resp.keys())}")
print(json.dumps(resp, ensure_ascii=False, indent=2))

# 2. 获取用例库列表
print("\n" + "=" * 50)
print("2. 用例库列表（无参数）")
r = s.get("http://localhost:8000/api/v1/testcases/library")
print(f"Status: {r.status_code}")
if r.status_code == 200:
    data = r.json()
    print(f"Keys: {list(data.keys())}")
    items = data.get("items", [])
    print(f"Total items: {len(items)}")
else:
    print(f"Error: {r.text[:300]}")

# 3. 获取单个用例
print("\n" + "=" * 50)
print("3. 获取单个用例")
did = resp.get("created", [{}])[0].get("id", "N/A")
print(f"Case ID: {did}")
r = s.get(f"http://localhost:8000/api/v1/testcases/library/{did}")
print(f"Status: {r.status_code}")
if r.status_code == 200:
    case = r.json()
    print(f"steps: {case.get('steps')}")
    print(f"preconditions: {case.get('preconditions')}")
    print(f"test_data: {case.get('test_data')}")
else:
    print(f"Error: {r.text[:300]}")

# 4. 清理
print("\n" + "=" * 50)
print("4. 清理")
r = s.delete(f"http://localhost:8000/api/v1/testcases/library/{did}/hard")
print(f"Delete status: {r.status_code}")