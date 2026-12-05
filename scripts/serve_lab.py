import argparse, secrets, json
from pathlib import Path
from waitress import serve
from werkzeug.security import generate_password_hash
from app import create_app, connect_db
p=argparse.ArgumentParser(); p.add_argument('--database',required=True); p.add_argument('--credentials',required=True)
a=p.parse_args(); c=json.loads(Path(a.credentials).read_text())
app=create_app({'TESTING':True,'DATABASE':a.database,'SECRET_KEY':secrets.token_hex(32)})
db=connect_db(a.database)
with db:
 db.execute('INSERT INTO users(email,password_hash,first_name,phone,role) VALUES(?,?,?,?,?)',(c['email'],generate_password_hash(c['password']),'Load user','+70000000004','user'))
db.close()
serve(app,host='127.0.0.1',port=5058,threads=8)
