import requests
import pytest

pytestmark = pytest.mark.integration


def session_for(base, admin=False):
    s = requests.Session()
    csrf = s.get(base+'/api/auth/session', timeout=10).json()['csrf_token']
    s.headers['X-CSRF-Token'] = csrf
    data = {'email': 'admin@example.test' if admin else 'integration@example.test',
            'password': 'TestingAdmin123!' if admin else 'TestingBuyer123!',
            'first_name': 'Integration', 'phone': '+70000000003'}
    r = s.post(base+('/api/auth/login' if admin else '/api/auth/register'), json=data, timeout=10)
    assert r.status_code == (200 if admin else 201)
    s.headers['X-CSRF-Token'] = r.json()['csrf_token']
    return s


def test_http_get(live_server):
    r = requests.get(live_server+'/api/fillings', timeout=10)
    assert r.status_code == 200 and len(r.json()) == 8


def test_http_post_and_read(live_server, payload):
    with session_for(live_server) as s:
        r = s.post(live_server+'/api/orders', json=payload, timeout=10)
        assert r.status_code == 201
        saved = s.get(live_server+'/api/orders/'+str(r.json()['order_id']), timeout=10)
        assert saved.status_code == 200 and saved.json()['total_price'] == 18300


def test_http_put(live_server, payload):
    with session_for(live_server, admin=True) as s:
        pk = s.post(live_server+'/api/orders', json=payload, timeout=10).json()['order_id']
        r = s.put(f'{live_server}/api/orders/{pk}', json={'status': 'ready'}, timeout=10)
        assert r.status_code == 200
        assert s.get(f'{live_server}/api/orders/{pk}', timeout=10).json()['status'] == 'ready'


def test_http_delete(live_server, payload):
    with session_for(live_server, admin=True) as s:
        pk = s.post(live_server+'/api/orders', json=payload, timeout=10).json()['order_id']
        assert s.delete(f'{live_server}/api/orders/{pk}', timeout=10).status_code == 204
        assert s.get(f'{live_server}/api/orders/{pk}', timeout=10).status_code == 404


def test_http_bad_json(live_server):
    with session_for(live_server) as s:
        r = s.post(live_server+'/api/orders', data='{bad', headers={'Content-Type': 'application/json'}, timeout=10)
        assert r.status_code == 400 and 'error' in r.json()


def test_http_missing_id(live_server):
    with session_for(live_server) as s:
        assert s.get(live_server+'/api/orders/999999', timeout=10).status_code == 404


def test_http_no_auth(live_server):
    r = requests.get(live_server+'/api/orders', timeout=10)
    assert r.status_code == 401


def test_http_public_pages_and_assets(live_server):
    for path in ['/', '/projectNA3.html', '/cart.html', '/main.css', '/sheker.jpeg']:
        r = requests.get(live_server+path, timeout=10)
        assert r.status_code == 200, path
