from contextlib import closing
import pytest
from app import connect_db
from conftest import csrf, login_admin, register

pytestmark = pytest.mark.security


def test_empty_password_rejected(client):
    r = client.post('/api/auth/register', headers=csrf(client), json={
        'email': 'weak@example.test', 'password': '', 'first_name': 'Test', 'phone': '+70000000001'})
    assert r.status_code == 400


def test_wrong_login(client):
    r = client.post('/api/auth/login', headers=csrf(client), json={'email': 'missing@example.test', 'password': 'Incorrect123!'})
    assert r.status_code == 401 and 'Неверная' in r.json['error']


def test_unauthorized_api(client, payload):
    assert client.get('/api/orders').status_code == 401
    assert client.post('/api/orders', headers=csrf(client), json=payload).status_code == 401


def test_malformed_json(buyer):
    r = buyer.post('/api/orders', headers=csrf(buyer), data='{broken', content_type='application/json')
    assert r.status_code == 400


def test_user_cannot_administer(buyer, payload):
    pk = buyer.post('/api/orders', headers=csrf(buyer), json=payload).json['order_id']
    assert buyer.get('/finance').status_code == 403
    assert buyer.get('/finance.html').status_code == 403
    assert buyer.get('/orders.html').status_code == 403
    assert buyer.put(f'/api/orders/{pk}', headers=csrf(buyer), json={'status': 'ready'}).status_code == 403
    assert buyer.delete(f'/api/orders/{pk}', headers=csrf(buyer)).status_code == 403


def test_other_user_cannot_read_order(buyer, payload, app):
    pk = buyer.post('/api/orders', headers=csrf(buyer), json=payload).json['order_id']
    other = app.test_client(); register(other, 'other@example.test')
    assert other.get(f'/api/orders/{pk}').status_code == 403
    assert other.get('/api/orders').json == []


def test_registration_cannot_assign_admin(client):
    r = client.post('/api/auth/register', headers=csrf(client), json={
        'email': 'attacker@example.test', 'password': 'Testing12345', 'first_name': 'Test',
        'phone': '+70000000001', 'role': 'admin'})
    assert r.status_code == 201 and r.json['user']['role'] == 'user'


@pytest.mark.parametrize('path', ['/sheker.db','/app.py','/init_db.py','/.git/config',
                                 '/instance/sheker.db','/instance/.session-key','/reports/private/admin.txt'])
def test_private_files_not_served(client, path):
    assert client.get(path).status_code == 404


def test_csrf_required(buyer, payload):
    assert buyer.post('/api/orders', json=payload).status_code == 403
    assert buyer.post('/api/orders', json=payload, headers={'X-CSRF-Token': 'wrong'}).status_code == 403


def test_logout_revokes_session(buyer):
    assert buyer.post('/api/auth/logout', headers=csrf(buyer), json={}).status_code == 200
    assert buyer.get('/api/orders').status_code == 401


def test_hashes_and_logs_do_not_expose_password(client, app, caplog):
    register(client)
    with closing(connect_db(app.config['DATABASE'])) as db:
        stored = db.execute("SELECT password_hash FROM users WHERE email='buyer@example.test'").fetchone()[0]
    assert stored.startswith('scrypt:') and 'TestingBuyer123!' not in stored
    assert 'password_hash' not in client.get('/api/auth/session').text
    assert 'TestingBuyer123!' not in caplog.text
    assert 'buyer@example.test' not in caplog.text


def test_sql_injection_is_literal(buyer, payload, app):
    payload['customer_name'] = "Robert'); DROP TABLE orders;--"
    assert buyer.post('/api/orders', headers=csrf(buyer), json=payload).status_code == 201
    with closing(connect_db(app.config['DATABASE'])) as db:
        assert db.execute('SELECT customer_name FROM orders').fetchone()[0] == payload['customer_name']


def test_html_is_escaped_in_admin(buyer, payload):
    payload['customer_name'] = '<script>alert(1)</script>'
    buyer.post('/api/orders', headers=csrf(buyer), json=payload)
    login_admin(buyer)
    html = buyer.get('/finance').text
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;' in html


def test_cookie_and_security_headers(client):
    r = client.get('/api/auth/session')
    cookie = r.headers['Set-Cookie']
    assert 'HttpOnly' in cookie and 'SameSite=Lax' in cookie
    assert r.headers['Cache-Control'] == 'no-store'
    assert r.headers['X-Content-Type-Options'] == 'nosniff'


def test_login_rate_limit(client, app):
    app.config['AUTH_RATE_LIMIT'] = True
    headers = csrf(client)
    for _ in range(15):
        assert client.post('/api/auth/login', json={}, headers=headers).status_code == 400
    assert client.post('/api/auth/login', json={}, headers=headers).status_code == 429
