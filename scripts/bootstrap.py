"""Bootstrap a local admin once. Random credential stays in ignored instance/."""
import secrets
from pathlib import Path
from app import create_app, connect_db
from werkzeug.security import generate_password_hash

def main():
 app=create_app(); db=connect_db(app.config['DATABASE'])
 try:
  if db.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
   print('Account ready. Local access details: instance/admin-access.txt'); return
  password=secrets.token_urlsafe(18)+'1A'
  with db:
   db.execute('INSERT INTO users(email,password_hash,first_name,phone,role) VALUES(?,?,?,?,?)',
              ('admin@sheker.local',generate_password_hash(password),'Администратор','+70000000000','admin'))
  Path('instance/admin-access.txt').write_text('Вход: http://127.0.0.1:5000/?login=1\nПочта: admin@sheker.local\nПароль: '+password+'\n',encoding='utf-8')
  print('Admin created. Open instance/admin-access.txt for your private password.')
 finally: db.close()
if __name__=='__main__': main()
