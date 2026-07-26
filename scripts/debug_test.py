"""Debug individual failing tests"""
import requests
import json

BASE = "http://localhost:8000/api/v1"

# Login
r = requests.post(f"{BASE}/auth/login", json={"username": "test", "password": "Demo@1234"})
token = r.json()["data"]["token"]
print(f"Login OK, token={token[:20]}...")

# Test 1: Get non-existent test case
print("\n--- Test: Get non-existent test case ---")
r = requests.get(f"{BASE}/testcases/library/99999", headers={"Authorization": f"Bearer {token}"})
print(f"Status: {r.status_code}, Response: {r.text[:200]}")

# Test 2: Create usability test case
print("\n--- Test: Create usability test case ---")
r = requests.post(f"{BASE}/testcases/library", json={
    "title": "可用性测试-自动化测试用例",
    "test_type": "可用性测试",
    "test_method": "场景法",
    "module": "综合测试",
    "priority": "P2",
    "steps": ["执行可用性测试步骤"],
    "expected_result": "可用性测试通过"
}, headers={"Authorization": f"Bearer {token}"})
print(f"Status: {r.status_code}, Response: {r.text[:300]}")

# Test 3: Create persistence test case
print("\n--- Test: Create persistence test case ---")
r = requests.post(f"{BASE}/testcases/library", json={
    "title": "持久化测试-数据验证用例",
    "description": "验证登出后重新登录数据仍然存在",
    "test_type": "功能测试",
    "test_method": "场景法",
    "module": "持久化测试",
    "priority": "P0",
    "steps": ["1. 创建数据", "2. 登出", "3. 重新登录", "4. 验证数据存在"],
    "expected_result": "数据在重新登录后仍然存在",
    "tags": ["持久化测试"]
}, headers={"Authorization": f"Bearer {token}"})
print(f"Status: {r.status_code}, Response: {r.text[:200]}")