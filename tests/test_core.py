from contextlib import closing
import sqlite3
import pytest
from app import connect_db, initialize_database, password_valid
from conftest import csrf, login_admin, register


def test_order_prices_are_recalculated(buyer, payload, app):
    r = buyer.post('/api/orders', headers=csrf(buyer), json=payload)
    assert r.status_code == 201 and r.json['total_price'] == 18300
    with closing(connect_db(app.config['DATABASE'])) as db:
        order = db.execute('SELECT * FROM orders WHERE id=?', (r.json['order_id'],)).fetchone()
        assert order['total_price'] == 18300
        assert db.execute('SELECT qty,price FROM order_items').fetchone()['price'] == 8900


@pytest.mark.parametrize('qty', [0, -1, 101, 1.5, '2', True, None])
def test_invalid_quantities(buyer, payload, qty):
    payload['items'][0]['qty'] = qty
    assert buyer.post('/api/orders', headers=csrf(buyer), json=payload).status_code == 400


@pytest.mark.parametrize('qty', [1, 100])
def test_quantity_boundaries(buyer, payload, qty):
    payload['items'][0]['qty'] = qty
    assert buyer.post('/api/orders', headers=csrf(buyer), json=payload).json['total_price'] == 8900*qty+500


@pytest.mark.parametrize('data', [{}, [], None, {'customer_name': 'x'}, {'items': []}])
def test_empty_and_invalid_payload(buyer, data):
    assert buyer.post('/api/orders', headers=csrf(buyer), json=data).status_code == 400


def test_unknown_filling(buyer, payload):
    payload['items'][0]['filling_code'] = 'missing'
    assert buyer.post('/api/orders', headers=csrf(buyer), json=payload).status_code == 404


def test_duplicate_request_is_one_order(buyer, payload):
    headers = {**csrf(buyer), 'Idempotency-Key': 'test-key-123'}
    first = buyer.post('/api/orders', headers=headers, json=payload)
    second = buyer.post('/api/orders', headers=headers, json=payload)
    assert first.status_code == 201 and second.status_code == 200
    assert first.json['order_id'] == second.json['order_id']
    assert len(buyer.get('/api/orders').json) == 1


def test_database_crud_and_commit(app):
    with closing(connect_db(app.config['DATABASE'])) as db:
        with db:
            pk = db.execute('INSERT INTO expenses(name,amount) VALUES(?,?)', ('Test expense', 100)).lastrowid
        assert db.execute('SELECT amount FROM expenses WHERE id=?', (pk,)).fetchone()[0] == 100
        with db:
            db.execute('UPDATE expenses SET amount=? WHERE id=?', (250, pk))
        assert db.execute('SELECT amount FROM expenses WHERE id=?', (pk,)).fetchone()[0] == 250
    with closing(connect_db(app.config['DATABASE'])) as db:
        assert db.execute('SELECT amount FROM expenses WHERE id=?', (pk,)).fetchone()[0] == 250
        with db:
            db.execute('DELETE FROM expenses WHERE id=?', (pk,))
        assert db.execute('SELECT * FROM expenses WHERE id=?', (pk,)).fetchone() is None


def test_transaction_rollback_not_null(app):
    with closing(connect_db(app.config['DATABASE'])) as db:
        before = db.execute('SELECT COUNT(*) FROM expenses').fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            with db:
                db.execute('INSERT INTO expenses(name,amount) VALUES(?,?)', ('Temporary', 50))
                db.execute('INSERT INTO expenses(name,amount) VALUES(?,?)', (None, 100))
        assert db.execute('SELECT COUNT(*) FROM expenses').fetchone()[0] == before
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'


def test_api_transaction_rolls_back_parent(buyer, payload, app, caplog):
    with closing(connect_db(app.config['DATABASE'])) as db:
        db.execute("CREATE TRIGGER fail_item BEFORE INSERT ON order_items BEGIN SELECT RAISE(ABORT, 'forced test failure'); END")
        db.commit()
    r = buyer.post('/api/orders', headers=csrf(buyer), json=payload)
    assert r.status_code == 400
    with closing(connect_db(app.config['DATABASE'])) as db:
        assert db.execute('SELECT COUNT(*) FROM orders').fetchone()[0] == 0
        assert db.execute('SELECT COUNT(*) FROM order_items').fetchone()[0] == 0
    assert 'forced test failure' not in r.text
    assert payload['phone'] not in caplog.text


def test_migration_is_repeatable(app):
    initialize_database(app.config['DATABASE'])
    initialize_database(app.config['DATABASE'])
    with closing(connect_db(app.config['DATABASE'])) as db:
        assert db.execute('SELECT COUNT(*) FROM fillings').fetchone()[0] == 8
        assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1


@pytest.mark.parametrize('value,valid', [('', False), ('short1', False), ('abcdefghij', False),
                                       ('1234567890', False), ('Abcdefgh12', True), ('a1'+'x'*127, False)])
def test_password_policy(value, valid):
    assert password_valid(value) is valid


def test_payment_is_explicitly_demo(buyer, payload):
    order_id = buyer.post('/api/orders', headers=csrf(buyer), json=payload).json['order_id']
    for method in ['Kaspi', 'Halyk Bank']:
        r = buyer.post(f'/api/orders/{order_id}/payment', headers=csrf(buyer), json={'method': method})
        assert r.status_code == 200 and r.json['charged'] is False
    assert buyer.post(f'/api/orders/{order_id}/payment', headers=csrf(buyer), json={'method': 'invalid'}).status_code == 400


def test_profile_update(buyer):
    r = buyer.put('/api/auth/profile', headers=csrf(buyer), json={
        'email': 'new@example.test', 'first_name': 'New name', 'phone': '+70000000002'})
    assert r.status_code == 200
    assert buyer.get('/api/auth/session').json['user']['first_name'] == 'New name'
