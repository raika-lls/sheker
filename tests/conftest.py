import secrets
import threading
from contextlib import closing
import pytest
from waitress import create_server
from werkzeug.security import generate_password_hash
from app import create_app, connect_db

@pytest.fixture
def app(tmp_path):
    app = create_app({'TESTING': True, 'DATABASE': str(tmp_path/'test.db'),
                      'SECRET_KEY': secrets.token_hex(32), 'AUTH_RATE_LIMIT': False})
    with closing(connect_db(app.config['DATABASE'])) as db:
        with db:
            db.execute('INSERT INTO users(email,password_hash,first_name,phone,role) VALUES(?,?,?,?,?)',
                       ('admin@example.test', generate_password_hash('TestingAdmin123!'), 'Admin', '+70000000001', 'admin'))
    return app

@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client):
    return {'X-CSRF-Token': client.get('/api/auth/session').json['csrf_token']}


def register(client, email='buyer@example.test'):
    response = client.post('/api/auth/register', headers=csrf(client), json={
        'email': email, 'password': 'TestingBuyer123!', 'first_name': 'Buyer', 'phone': '+70000000002'})
    assert response.status_code == 201
    return response.json


def login_admin(client):
    response = client.post('/api/auth/login', headers=csrf(client),
                           json={'email': 'admin@example.test', 'password': 'TestingAdmin123!'})
    assert response.status_code == 200


@pytest.fixture
def buyer(client):
    register(client)
    return client


@pytest.fixture
def payload():
    return {'customer_name': 'Test Buyer', 'phone': '+70000000002', 'cake_code': 'bento',
            'size_cm': 10, 'candles_postcard': True, 'items': [{'filling_code': 'oreo', 'qty': 2}],
            'total_price': 1}


@pytest.fixture
def live_server(app):
    server = create_server(app, host='127.0.0.1', port=0, threads=4)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    yield 'http://127.0.0.1:' + str(server.effective_port)
    server.close()
    server.task_dispatcher.shutdown()
    thread.join(timeout=3)
