"""清理所有e2e测试数据（包括软删除的）"""
import requests

s = requests.Session()
r = s.post("http://localhost:8000/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
token = r.json()["data"]["token"]
s.headers.update({"Authorization": f"Bearer {token}"})

# Get all items
r = s.get("http://localhost:8000/api/v1/testcases/library", params={"page_size": 200})
items = r.json().get("items", [])

e2e_items = [i for i in items if i.get("test_id", "").startswith("e2e-import-")]
print(f"Active e2e items: {len(e2e_items)}")
for item in e2e_items:
    did = item["id"]
    tid = item["test_id"]
    r2 = s.delete(f"http://localhost:8000/api/v1/testcases/library/{did}/hard")
    print(f"  Delete {tid} (id={did}): {r2.status_code}")

# Verify cleanup
r = s.get("http://localhost:8000/api/v1/testcases/library", params={"page_size": 200})
items = r.json().get("items", [])
remaining = [i for i in items if i.get("test_id", "").startswith("e2e-import-")]
print(f"Remaining: {len(remaining)}")
if remaining:
    for item in remaining:
        print(f"  {item['test_id']} (id={item['id']})")
print("Cleanup done")