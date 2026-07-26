import requests
for p in ['MyP@ss456', 'NewP@ss789', 'Pass@1234', 'test123']:
    r = requests.post('http://localhost:8000/api/v1/auth/login', json={'username': 'test', 'password': p})
    print(f"{p}: {r.status_code} {r.json().get('message', '')}")