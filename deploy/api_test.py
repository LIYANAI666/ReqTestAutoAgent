import os

import requests, json

ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not ADMIN_USER or not ADMIN_PASSWORD:
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")

# login
r = requests.post("http://127.0.0.1:8000/api/v1/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PASSWORD})
token = r.json()["data"]["token"]
print(f"Token: {token[:30]}...")

# get list
r = requests.get("http://127.0.0.1:8000/api/v1/testcases/library", headers={"Authorization": f"Bearer {token}"})
items = r.json().get("items", [])
print(f"用例数: {len(items)}")
for i in items[:3]:
    print(f"  id={i['id']}, test_id={i['test_id']}")

# batch delete
r = requests.delete("http://127.0.0.1:8000/api/v1/testcases/library/batch/delete", 
    headers={"Authorization": f"Bearer {token}"}, json={"ids": [1]})
print(f"批量删除(id=1): status={r.status_code}, body={r.text[:200]}")

# verify
r = requests.get("http://127.0.0.1:8000/api/v1/testcases/library", headers={"Authorization": f"Bearer {token}"})
items = r.json().get("items", [])
print(f"删除后用例数: {len(items)}")