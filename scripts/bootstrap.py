"""Create a fresh local admin credential on every manual project launch."""
import secrets
from pathlib import Path
from app import create_app, connect_db
from werkzeug.security import generate_password_hash

def main():
 app=create_app(); db=connect_db(app.config['DATABASE'])
 try:
  password=secrets.token_urlsafe(18)+'1A'
  with db:
   admin=db.execute("SELECT id FROM users WHERE email=?", ('admin@sheker.local',)).fetchone()
   if admin:
    db.execute("UPDATE users SET password_hash=?, role='admin' WHERE id=?",
               (generate_password_hash(password), admin[0]))
   else:
    db.execute('INSERT INTO users(email,password_hash,first_name,phone,role) VALUES(?,?,?,?,?)',
               ('admin@sheker.local',generate_password_hash(password),'Администратор','+70000000000','admin'))
  Path('instance/admin-access.txt').write_text('Вход: http://127.0.0.1:5000/?login=1\nПочта: admin@sheker.local\nПароль: '+password+'\n',encoding='utf-8')
  print('Admin created. Open instance/admin-access.txt for your private password.')
 finally: db.close()
if __name__=='__main__': main()
