"""Sheker: original storefront, authenticated API and isolated SQLite storage."""
import os
import re
import secrets
import shutil
import smtplib
import sqlite3
import time
from collections import defaultdict, deque
from datetime import timedelta
from email.message import EmailMessage
from functools import wraps
from io import BytesIO
from pathlib import Path
from threading import Lock
from flask import Flask, Response, abort, g, jsonify, redirect, render_template, request, send_from_directory, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

ROOT = Path(__file__).resolve().parent
CAKES = {'lambet', 'bento', 'lamben', 'cupcake', 'capeben', 'capelambet', 'macarons', 'benmaca', 'becmaca'}
FILLINGS = [('oreo', 'Бенто-орео', 8900), ('cherry', 'Бенто-вишня-кокос', 9900),
            ('carrot', 'Бенто-морковь', 8900), ('sakura', 'Бенто-сакура', 8900),
            ('honey', 'Бенто-медовик', 8900), ('strawberry', 'Бенто-клубника с молоком', 8900),
            ('banoffee', 'Бенто-баноффи', 9900), ('genn', 'Бенто-ген пати', 8900)]


def connect_db(path):
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    return conn


def initialize_database(path):
    """Additive migration. Never reset existing orders, catalog or expenses."""
    conn = connect_db(path)
    try:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS cakes (id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL, image TEXT, description TEXT);
        CREATE TABLE IF NOT EXISTS fillings (id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL, price INTEGER NOT NULL CHECK(price >= 0), image TEXT, description TEXT);
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, first_name TEXT NOT NULL, last_name TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin')));
        CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer_name TEXT NOT NULL,
            phone TEXT NOT NULL, cake_code TEXT NOT NULL, size_cm INTEGER NOT NULL,
            candles_postcard INTEGER DEFAULT 0, custom_design INTEGER DEFAULT 0, comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, total_price INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS order_items (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL,
            filling_code TEXT NOT NULL, qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 100),
            price INTEGER NOT NULL CHECK(price >= 0), FOREIGN KEY(order_id) REFERENCES orders(id));
        CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
            amount INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        ''')
        columns = {r['name'] for r in conn.execute('PRAGMA table_info(orders)')}
        additions = {'total_price': 'INTEGER NOT NULL DEFAULT 0', 'user_id': 'INTEGER REFERENCES users(id)',
                     'status': "TEXT NOT NULL DEFAULT 'new'", 'payment_method': 'TEXT', 'request_key': 'TEXT',
                     'payment_status': "TEXT NOT NULL DEFAULT 'pending'", 'paid_at': 'TIMESTAMP',
                     'receipt_sent_at': 'TIMESTAMP', 'receipt_email': 'TEXT'}
        for name, declaration in additions.items():
            if name not in columns:
                conn.execute(f'ALTER TABLE orders ADD COLUMN {name} {declaration}')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id)')
        conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_request ON orders(user_id, request_key)')
        for code, name, price in FILLINGS:
            conn.execute('INSERT OR IGNORE INTO fillings(code,name,price,image) VALUES(?,?,?,?)',
                         (code, name, price, code + '.jpeg'))
        conn.commit()
    finally:
        conn.close()


def text_field(data, key, maximum=100, required=True):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value.strip()) > maximum or (required and not value.strip()):
        abort(400, description=f'Проверьте поле {key}')
    return value.strip()


def password_valid(value):
    return (isinstance(value, str) and 10 <= len(value) <= 128
            and any(c.isalpha() for c in value) and any(c.isdigit() for c in value))


def create_app(config=None):
    app = Flask(__name__, template_folder=str(ROOT), static_folder=None)
    instance = ROOT / 'instance'
    app.config.from_mapping(DATABASE=os.environ.get('SHEKER_DATABASE', str(instance / 'sheker.db')),
                            SECRET_KEY=os.environ.get('SHEKER_SECRET_KEY'), MAX_CONTENT_LENGTH=64 * 1024,
                            SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                            SESSION_COOKIE_SECURE=os.environ.get('SHEKER_HTTPS') == '1',
                            PERMANENT_SESSION_LIFETIME=timedelta(hours=8), AUTH_RATE_LIMIT=True)
    if config:
        app.config.update(config)
    db_path = Path(app.config['DATABASE'])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if not app.config.get('TESTING') and not db_path.exists() and (ROOT / 'sheker.db').exists():
        shutil.copy2(ROOT / 'sheker.db', db_path)
    if not app.config['SECRET_KEY']:
        instance.mkdir(exist_ok=True)
        secret_file = instance / '.session-key'
        try:
            with secret_file.open('x', encoding='utf-8') as f:
                f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        app.config['SECRET_KEY'] = secret_file.read_text(encoding='utf-8')
    initialize_database(db_path)
    attempts = defaultdict(deque)
    attempts_lock = Lock()

    def db():
        if 'db' not in g:
            g.db = connect_db(app.config['DATABASE'])
        return g.db

    @app.teardown_appcontext
    def close_db(error=None):
        connection = g.pop('db', None)
        if connection is not None:
            connection.close()

    def user_json(user):
        return {k: user[k] for k in ('id', 'email', 'first_name', 'last_name', 'phone', 'role')}

    def current_user():
        return db().execute('SELECT * FROM users WHERE id=?', (session.get('uid'),)).fetchone()

    def require_user(admin=False):
        def decorate(function):
            @wraps(function)
            def wrapper(*args, **kwargs):
                g.user = current_user()
                if not g.user:
                    abort(401, description='Войдите в аккаунт')
                if admin and g.user['role'] != 'admin':
                    abort(403, description='Доступ только для администратора')
                return function(*args, **kwargs)
            return wrapper
        return decorate

    def body():
        if not request.is_json:
            abort(400, description='Ожидается JSON')
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, description='Некорректный JSON')
        return data

    @app.before_request
    def csrf_protection():
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            supplied = request.headers.get('X-CSRF-Token', '')
            if not supplied or not secrets.compare_digest(supplied, session.get('csrf', '')):
                abort(403, description='Обновите страницу и повторите запрос')

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if request.path.startswith('/api/') or request.path in ('/finance', '/finance.html', '/orders.html'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        if error.code == 401 and not request.path.startswith('/api/'):
            return redirect('/?login=1')
        return jsonify(error=error.description), error.code

    @app.errorhandler(sqlite3.Error)
    def database_error(error):
        db().rollback()
        app.logger.warning('database_operation_failed: %s', type(error).__name__)
        return jsonify(error='Не удалось сохранить данные. Повторите запрос.'), 400

    @app.errorhandler(Exception)
    def unexpected_error(error):
        app.logger.error('request_failed: %s', type(error).__name__)
        return jsonify(error='Внутренняя ошибка сервера'), 500

    @app.get('/api/auth/session')
    def auth_session():
        session.setdefault('csrf', secrets.token_urlsafe(32))
        user = current_user()
        return jsonify(user=user_json(user) if user else None, csrf_token=session['csrf'])

    def auth_limit():
        if not app.config['AUTH_RATE_LIMIT']:
            return
        now = time.monotonic()
        key = request.remote_addr
        with attempts_lock:
            for address in list(attempts):
                while attempts[address] and attempts[address][0] < now - 60:
                    attempts[address].popleft()
                if not attempts[address]:
                    del attempts[address]
            if len(attempts[key]) >= 15:
                abort(429, description='Слишком много попыток. Подождите минуту.')
            attempts[key].append(now)

    def profile_fields(data):
        email = text_field(data, 'email', 254).lower()
        phone = text_field(data, 'phone', 24)
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
            abort(400, description='Проверьте почту')
        if not re.fullmatch(r'\+?[0-9 ()-]{7,24}', phone):
            abort(400, description='Проверьте телефон')
        return email, text_field(data, 'first_name'), text_field(data, 'last_name', required=False), phone

    @app.post('/api/auth/register')
    def register():
        auth_limit()
        data = body()
        email, first, last, phone = profile_fields(data)
        if not password_valid(data.get('password')):
            abort(400, description='Пароль: от 10 до 128 символов, буквы и цифры')
        hashed = generate_password_hash(data['password'])
        try:
            with db():
                cursor = db().execute('INSERT INTO users(email,password_hash,first_name,last_name,phone) VALUES(?,?,?,?,?)',
                                      (email, hashed, first, last, phone))
        except sqlite3.IntegrityError:
            abort(409, description='Эта почта уже зарегистрирована')
        session.clear()
        session.update(uid=cursor.lastrowid, csrf=secrets.token_urlsafe(32))
        session.permanent = True
        return jsonify(user=user_json(current_user()), csrf_token=session['csrf']), 201

    dummy_hash = generate_password_hash(secrets.token_urlsafe(24))

    @app.post('/api/auth/login')
    def login():
        auth_limit()
        data = body()
        email = text_field(data, 'email', 254).lower()
        password = text_field(data, 'password', 128)
        user = db().execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        valid = check_password_hash(user['password_hash'] if user else dummy_hash, password)
        if not user or not valid:
            abort(401, description='Неверная почта или пароль')
        session.clear()
        session.update(uid=user['id'], csrf=secrets.token_urlsafe(32))
        session.permanent = True
        return jsonify(user=user_json(user), csrf_token=session['csrf'])

    @app.post('/api/auth/logout')
    def logout():
        session.clear()
        return jsonify(success=True)

    @app.put('/api/auth/profile')
    @require_user()
    def update_profile():
        email, first, last, phone = profile_fields(body())
        with db():
            db().execute('UPDATE users SET email=?,first_name=?,last_name=?,phone=? WHERE id=?',
                         (email, first, last, phone, g.user['id']))
        return jsonify(user=user_json(current_user()))

    @app.get('/')
    @app.get('/index.html')
    def index():
        return render_template('index.html', cakes=db().execute('SELECT * FROM cakes').fetchall())

    @app.get('/fillings')
    def fillings_page():
        return render_template('projectNA3.html')

    @app.get('/api/fillings')
    def fillings():
        return jsonify([dict(row) for row in db().execute('SELECT * FROM fillings ORDER BY id')])

    def find_order(order_id):
        order = db().execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
        if order is None:
            abort(404, description='Заказ не найден')
        if g.user['role'] != 'admin' and order['user_id'] != g.user['id']:
            abort(403, description='Нет доступа к этому заказу')
        return order

    @app.get('/api/orders')
    @require_user()
    def orders_list():
        if g.user['role'] == 'admin':
            rows = db().execute('SELECT * FROM orders ORDER BY id DESC LIMIT 200').fetchall()
        else:
            rows = db().execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 200', (g.user['id'],)).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.get('/api/orders/<int:order_id>')
    @require_user()
    def order_get(order_id):
        order = dict(find_order(order_id))
        order['items'] = [dict(r) for r in db().execute('SELECT * FROM order_items WHERE order_id=?', (order_id,))]
        return jsonify(order)

    def order_values(data):
        name = text_field(data, 'customer_name')
        phone = text_field(data, 'phone', 24)
        if not re.fullmatch(r'\+?[0-9 ()-]{7,24}', phone):
            abort(400, description='Проверьте телефон')
        code = data.get('cake_code', 'bento')
        size = data.get('size_cm', 10)
        if not isinstance(code, str) or code not in CAKES or type(size) is not int or size not in (10, 15):
            abort(400, description='Неизвестный торт или размер')
        extras = data.get('candles_postcard', False)
        custom = data.get('custom_design', False)
        if type(extras) is not bool or type(custom) is not bool:
            abort(400, description='Дополнения должны быть true или false')
        comment = text_field(data, 'comment', 1000, required=False)
        items = data.get('items')
        if not isinstance(items, list) or not 1 <= len(items) <= 30:
            abort(400, description='Добавьте от 1 до 30 позиций')
        lines = []
        for item in items:
            if not isinstance(item, dict) or type(item.get('qty')) is not int or not 1 <= item['qty'] <= 100:
                abort(400, description='Количество: от 1 до 100')
            filling_code = text_field(item, 'filling_code', 40)
            filling = db().execute('SELECT price FROM fillings WHERE code=?', (filling_code,)).fetchone()
            if filling is None:
                abort(404, description='Начинка не найдена')
            lines.append((filling_code, item['qty'], filling['price']))
        total = sum(qty * price for _, qty, price in lines) + (500 if extras else 0)
        return (name, phone, code, size, int(extras), int(custom), comment, total), lines

    @app.post('/api/orders')
    @require_user()
    def order_create():
        values, lines = order_values(body())
        key = request.headers.get('Idempotency-Key')
        if key and not re.fullmatch(r'[A-Za-z0-9_-]{8,100}', key):
            abort(400, description='Некорректный ключ заказа')
        with db():
            db().execute('BEGIN IMMEDIATE')
            existing = db().execute('SELECT id,total_price FROM orders WHERE user_id=? AND request_key=?',
                                    (g.user['id'], key)).fetchone() if key else None
            if existing:
                return jsonify(success=True, order_id=existing['id'], total_price=existing['total_price']), 200
            cursor = db().execute('''INSERT INTO orders(customer_name,phone,cake_code,size_cm,candles_postcard,
                custom_design,comment,total_price,user_id,request_key) VALUES(?,?,?,?,?,?,?,?,?,?)''',
                                  (*values, g.user['id'], key))
            order_id = cursor.lastrowid
            db().executemany('INSERT INTO order_items(order_id,filling_code,qty,price) VALUES(?,?,?,?)',
                             [(order_id, *line) for line in lines])
        return jsonify(success=True, order_id=order_id, total_price=values[-1]), 201

    @app.put('/api/orders/<int:order_id>')
    @require_user(admin=True)
    def order_update(order_id):
        find_order(order_id)
        status = body().get('status')
        if status not in ('new', 'preparing', 'ready', 'cancelled'):
            abort(400, description='Некорректный статус')
        with db():
            db().execute('UPDATE orders SET status=? WHERE id=?', (status, order_id))
        return jsonify(success=True, status=status)

    @app.delete('/api/orders/<int:order_id>')
    @require_user(admin=True)
    def order_delete(order_id):
        find_order(order_id)
        with db():
            db().execute('DELETE FROM order_items WHERE order_id=?', (order_id,))
            db().execute('DELETE FROM orders WHERE id=?', (order_id,))
        return '', 204

    @app.post('/api/orders/<int:order_id>/payment')
    @require_user()
    def payment(order_id):
        order = find_order(order_id)
        if order['status'] == 'cancelled':
            abort(409, description='Заказ отменён')
        method = body().get('method')
        if method not in ('Kaspi', 'Halyk Bank', 'Freedom Bank', 'Eurasian Bank'):
            abort(400, description='Выберите способ оплаты')
        with db():
            db().execute("UPDATE orders SET payment_method=?, payment_status='pending' WHERE id=?", (method, order_id))
        return jsonify(success=True, mode='demo', charged=False,
                       message='Учебная оплата: деньги не списываются', total_price=order['total_price'])

    def payment_order(order_id):
        row = db().execute('''SELECT orders.*, users.email AS user_email
                              FROM orders LEFT JOIN users ON users.id=orders.user_id
                              WHERE orders.id=?''', (order_id,)).fetchone()
        if row is None:
            abort(404, description='Заказ не найден')
        return row

    def receipt_text(order):
        paid = order['paid_at'] or 'не подтверждена'
        return (f'ЧЕК «Шекер»\nЗаказ №{order["id"]}\n'
                f'Клиент: {order["customer_name"]}\nТелефон: {order["phone"]}\n'
                f'Торт: {order["cake_code"]}, размер: {order["size_cm"]} см\n'
                f'Сумма: {order["total_price"]} тг\nСпособ оплаты: {order["payment_method"] or "не выбран"}\n'
                f'Статус оплаты: {order["payment_status"]}\nДата подтверждения: {paid}\n')

    @app.post('/api/orders/<int:order_id>/payment/confirm')
    @require_user(admin=True)
    def payment_confirm(order_id):
        order = payment_order(order_id)
        if order['payment_status'] == 'paid':
            return jsonify(success=True, payment_status='paid', already_confirmed=True)
        with db():
            db().execute("UPDATE orders SET payment_status='paid', paid_at=CURRENT_TIMESTAMP WHERE id=?", (order_id,))
        return jsonify(success=True, payment_status='paid', mode='demo',
                       message='Оплата подтверждена в учебном режиме')

    @app.get('/api/orders/<int:order_id>/receipt')
    @require_user(admin=True)
    def receipt_download(order_id):
        order = payment_order(order_id)
        response = Response(receipt_text(order), mimetype='text/plain; charset=utf-8')
        response.headers['Content-Disposition'] = f'attachment; filename=sheker-receipt-{order_id}.txt'
        return response

    @app.post('/api/orders/<int:order_id>/receipt/email')
    @require_user(admin=True)
    def receipt_email(order_id):
        order = payment_order(order_id)
        recipient = (body().get('email') or order['receipt_email'] or order['user_email'] or '').strip()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', recipient):
            abort(400, description='Укажите корректный email клиента')
        host = os.getenv('SMTP_HOST', '').strip()
        user = os.getenv('SMTP_USER', '').strip()
        password = os.getenv('SMTP_PASSWORD', '')
        sender = os.getenv('SMTP_FROM', user).strip()
        if not host or not sender:
            return jsonify(success=False, sent=False, mode='demo',
                           message='SMTP не настроен. Чек можно скачать вручную.'), 503
        msg = EmailMessage()
        msg['Subject'] = f'Чек по заказу №{order_id} — Шекер'
        msg['From'] = sender
        msg['To'] = recipient
        msg.set_content(receipt_text(order))
        port = int(os.getenv('SMTP_PORT', '587'))
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if os.getenv('SMTP_TLS', '1') != '0':
                smtp.starttls()
            if user and password:
                smtp.login(user, password)
            smtp.send_message(msg)
        with db():
            db().execute("UPDATE orders SET receipt_email=?, receipt_sent_at=CURRENT_TIMESTAMP WHERE id=?",
                         (recipient, order_id))
        return jsonify(success=True, sent=True, email=recipient)

    @app.get('/admin')
    @app.get('/finance')
    @app.get('/finance.html')
    @require_user(admin=True)
    def finance():
        income = db().execute("SELECT COALESCE(SUM(total_price),0) FROM orders WHERE status != 'cancelled'").fetchone()[0]
        expense = db().execute('SELECT COALESCE(SUM(amount),0) FROM expenses').fetchone()[0]
        return render_template('finance.html', total_income=income, total_expense=expense, profit=income-expense,
                               orders=db().execute('SELECT * FROM orders ORDER BY id DESC LIMIT 200').fetchall(),
                               expenses=db().execute('SELECT * FROM expenses ORDER BY id DESC').fetchall(),
                               active_tab=request.args.get('tab', 'finance'))

    @app.get('/payments')
    @app.get('/payments.html')
    @require_user(admin=True)
    def payments_page():
        return render_template('payments.html', payments=db().execute('''
            SELECT orders.*, users.email AS user_email
            FROM orders LEFT JOIN users ON users.id=orders.user_id
            ORDER BY orders.id DESC LIMIT 200''').fetchall())

    @app.get('/orders.html')
    @require_user(admin=True)
    def orders_page():
        return render_template('orders.html', orders=db().execute('SELECT * FROM orders ORDER BY id DESC LIMIT 200').fetchall())

    public_pages = {'projectNA3.html', 'projectNA4.html', 'cart.html', 'reviews.html', 'cake-size-3d.html'}
    public_assets = {p.name for p in ROOT.iterdir()
                     if p.is_file() and p.suffix.lower() in {'.jpg', '.jpeg', '.png', '.glb', '.css', '.js'}}

    @app.get('/<path:filename>')
    def public_file(filename):
        if filename in public_pages:
            return render_template(filename)
        if filename in public_assets:
            return send_from_directory(ROOT, filename)
        abort(404)

    return app


if __name__ == '__main__':
    from waitress import serve
    serve(create_app(), host='127.0.0.1', port=int(os.environ.get('PORT', '5000')), threads=8)
