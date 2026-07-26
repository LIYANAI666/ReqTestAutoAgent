"""
执行3轮测试验证脚本
"""
import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

# 登录
print("=== 登录 ===")
r = requests.post(f"{BASE_URL}/auth/login", json={
    "username": "testverifier",
    "password": "Verify@12345"
})
data = r.json()
print(f"状态: {r.status_code}, 消息: {data.get('message')}")

token = data.get("data", {}).get("token", "")
user_id = data.get("data", {}).get("user", {}).get("user_id", "")
print(f"Token: {token[:20]}...")
print(f"UserID: {user_id}")

headers = {"Authorization": f"Bearer {token}"}

# 执行全部3轮测试
print("\n=== 执行全部3轮测试验证 ===")
r2 = requests.post(f"{BASE_URL}/verification/run/all", headers=headers)
result = r2.json()
print(f"总测试数: {result.get('data', {}).get('total')}")
print(f"通过: {result.get('data', {}).get('passed')}")
print(f"失败: {result.get('data', {}).get('failed')}")
print(f"通过率: {result.get('data', {}).get('pass_rate')}")

print("\n--- 详细结果 ---")
for item in result.get("data", {}).get("results", []):
    status = "PASS" if item["status"] == "pass" else "FAIL" if item["status"] == "fail" else "BLOCKED"
    emoji = "✅" if item["status"] == "pass" else "❌" if item["status"] == "fail" else "⚠️"
    print(f"  {emoji} [{item['round']}轮] {item['test_name']}: {status}")
    if item.get("issues_found"):
        print(f"       问题: {item['issues_found']}")
    if item.get("fix_description"):
        print(f"       修复: {item['fix_description']}")

# 生成测试报告
print("\n=== 生成测试报告 ===")
r3 = requests.get(f"{BASE_URL}/verification/report", headers=headers)
report_data = r3.json()
print(f"报告路径: {report_data.get('data', {}).get('filepath')}")
print(f"报告内容长度: {len(report_data.get('data', {}).get('report', ''))} 字符")

# 创建测试账号
print("\n=== 创建测试账号 ===")
r4 = requests.post(f"{BASE_URL}/verification/accounts", headers=headers)
accounts_data = r4.json()
print(f"消息: {accounts_data.get('message')}")
for acc in accounts_data.get("data", {}).get("accounts", []):
    print(f"  {acc['status']}: {acc['username']} ({acc.get('user_id', 'N/A')})")

print("\n=== 完成 ===")