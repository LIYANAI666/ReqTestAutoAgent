"""清理测试数据"""
import requests

BASE = 'http://localhost:8000/api/v1'
r = requests.post(f'{BASE}/auth/login', json={'username': 'test', 'password': 'Demo@1234'})
token = r.json()['data']['token']
headers = {'Authorization': f'Bearer {token}'}

# 清理重排测试模块的用例
r = requests.get(f'{BASE}/testcases/library?module=重排测试&page_size=50', headers=headers)
items = r.json().get('items', [])
for c in items:
    try:
        requests.delete(f'{BASE}/testcases/library/{c["id"]}/hard', headers=headers)
    except Exception as e:
        print(f'Failed to hard delete {c["id"]}: {e}')
        # 尝试软删除
        try:
            requests.delete(f'{BASE}/testcases/library/{c["id"]}', headers=headers)
        except Exception as e2:
            print(f'Failed to soft delete {c["id"]}: {e2}')

print(f'Cleaned {len(items)} cases from 重排测试 module')