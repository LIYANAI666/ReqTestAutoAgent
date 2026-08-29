import requests, json

# login
r = requests.post("http://127.0.0.1:8000/api/v1/auth/login", json={"username":"admin","password":"admin123"})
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