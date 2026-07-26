"""验证编号重排效果"""
import requests, json

BASE='http://localhost:8000/api/v1'
r=requests.post(f'{BASE}/auth/login', json={'username':'test','password':'Demo@1234'})
token=r.json()['data']['token']
headers={'Authorization': f'Bearer {token}'}

# Create 3 cases
for i in range(1,4):
    r=requests.post(f'{BASE}/testcases/library', json={
        'title': f'Test Renumber {i}',
        'test_type': '功能测试',
        'test_method': '场景法',
        'module': '重排测试',
        'priority': 'P2',
        'steps': [f'Step {i}'],
        'expected_result': f'Result {i}'
    }, headers=headers)
    print(f'Created case {i}: id={r.json().get("id")}, test_id={r.json().get("test_id")}')

# Get all cases
r=requests.get(f'{BASE}/testcases/library?module=重排测试&page_size=10', headers=headers)
items=r.json()['items']
print(f'\nBefore delete: {len(items)} cases')
for c in items:
    print(f'  {c["test_id"]}: {c["title"]}')

# Hard delete the middle one
middle_id = items[1]['id']
print(f'\nHard deleting id={middle_id} ({items[1]["test_id"]})...')
r=requests.delete(f'{BASE}/testcases/library/{middle_id}/hard', headers=headers)
print(f'Delete result: {json.dumps(r.json(), ensure_ascii=False)}')

# Check remaining cases
r=requests.get(f'{BASE}/testcases/library?module=重排测试&page_size=10', headers=headers)
items=r.json()['items']
print(f'\nAfter delete: {len(items)} cases')
for c in items:
    print(f'  {c["test_id"]}: {c["title"]}')

# Verify sequential numbering
ids = [c['test_id'] for c in items]
start_num = int(ids[0].replace('LIB-',''))
expected = [f'LIB-{i:06d}' for i in range(start_num, start_num + len(items))]
print(f'\nSequential check: {ids == expected}')
print(f'  Expected: {expected}')
print(f'  Got:      {ids}')

# Clean up
for c in items:
    requests.delete(f'{BASE}/testcases/library/{c["id"]}/hard', headers=headers)
print('Cleaned up')