import json
import time
import urllib.request

BASE = 'http://127.0.0.1:8000'

def post(path, data, headers=None):
    body = json.dumps(data).encode('utf-8')
    req = urllib.request.Request(BASE + path, data=body, method='POST')
    req.add_header('Content-Type', 'application/json')
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode('utf-8'))

login = post('/auth/login', {'username': 'testfarmer', 'password': 'farmer123'})
token = login['access_token']
headers = {'Authorization': f'Bearer {token}'}
payload = {'text': 'which crop is best for black soil in tamil nadu', 'language': 'en'}

times = []
for i in range(3):
    t0 = time.time()
    resp = post('/query', payload, headers=headers)
    dt = time.time() - t0
    times.append(dt)
    print(f'Run {i+1}: {dt:.2f}s | intent={resp.get("intent")}')
    preview = (resp.get('result') or '').replace('\n', ' ')[:180]
    print('  answer preview:', preview)

print('Average:', round(sum(times)/len(times), 2), 's')
