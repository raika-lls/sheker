"""Local admin setup. No default passwords or destructive resets."""
import argparse
import getpass
from app import create_app, connect_db, password_valid
from werkzeug.security import generate_password_hash


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['create-admin', 'init'])
    args = parser.parse_args()
    app = create_app()
    if args.command == 'init':
        print('База готова. Исходная sheker.db сохранена без изменений.')
        return
    email = input('Почта администратора: ').strip().lower()
    if '@' not in email or '.' not in email.rsplit('@', 1)[-1]:
        raise SystemExit('Укажите правильную почту')
    password = getpass.getpass('Новый пароль (минимум 10 символов, буквы и цифры): ')
    if not password_valid(password):
        raise SystemExit('Пароль не соответствует требованиям')
    if password != getpass.getpass('Повторите пароль: '):
        raise SystemExit('Пароли не совпадают')
    conn = connect_db(app.config['DATABASE'])
    try:
        with conn:
            existing = conn.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()
            if existing:
                conn.execute("UPDATE users SET role='admin',password_hash=? WHERE id=?",
                             (generate_password_hash(password), existing['id']))
            else:
                conn.execute('INSERT INTO users(email,password_hash,first_name,phone,role) VALUES(?,?,?,?,?)',
                             (email, generate_password_hash(password), 'Администратор', '+70000000000', 'admin'))
    finally:
        conn.close()
    print('Готово. На сайте нажмите «Войти» и используйте эту почту и пароль.')


if __name__ == '__main__':
    main()
