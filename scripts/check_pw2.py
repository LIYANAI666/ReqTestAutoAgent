import requests

# Login with Demo@1234
r = requests.post('http://localhost:8000/api/v1/auth/login', json={'username': 'test', 'password': 'Demo@1234'})
print('Login:', r.status_code)
if r.status_code == 200:
    token = r.json()['data']['token']
    print('Token:', token[:30])
    
    # Change password
    r = requests.put('http://localhost:8000/api/v1/auth/me/password', 
                     json={'old_password': 'Demo@1234', 'new_password': 'TempP@ss1'},
                     headers={'Authorization': f'Bearer {token}'})
    print('Change to TempP@ss1:', r.status_code, r.json())
    
    # Login with TempP@ss1
    r = requests.post('http://localhost:8000/api/v1/auth/login', json={'username': 'test', 'password': 'TempP@ss1'})
    print('Login TempP@ss1:', r.status_code)
    if r.status_code == 200:
        token2 = r.json()['data']['token']
        
        # Change back to Demo@1234
        r = requests.put('http://localhost:8000/api/v1/auth/me/password',
                         json={'old_password': 'TempP@ss1', 'new_password': 'Demo@1234'},
                         headers={'Authorization': f'Bearer {token2}'})
        print('Change back to Demo@1234:', r.status_code, r.json())
else:
    print('Response:', r.json())