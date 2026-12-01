import json
from pathlib import Path
from tempfile import TemporaryDirectory
from app import create_app,connect_db
from werkzeug.security import generate_password_hash

def main():
 out=Path('reports'); out.mkdir(exist_ok=True); rows=[]
 with TemporaryDirectory() as temp:
  app=create_app({'TESTING':True,'DATABASE':str(Path(temp)/'evidence.db'),'SECRET_KEY':'temporary-evidence-session','AUTH_RATE_LIMIT':False})
  client=app.test_client()
  def token(): return {'X-CSRF-Token':client.get('/api/auth/session').json['csrf_token']}
  def record(name,r,expected):
   rows.append({'scenario':name,'expected':expected,'actual':r.status_code,'response':r.get_json(silent=True),'passed':r.status_code==expected})
   if r.status_code!=expected: raise RuntimeError(name)
   return r
  record('GET catalog',client.get('/api/fillings'),200)
  record('Unauthorized protected API',client.get('/api/orders'),401)
  account={'email':'evidence@example.test','password':'EvidencePass123!','first_name':'Test','phone':'+70000000005'}
  record('Empty password',client.post('/api/auth/register',headers=token(),json={**account,'password':''}),400)
  record('Wrong login',client.post('/api/auth/login',headers=token(),json={'email':account['email'],'password':'WrongPass123'}),401)
  # Registration includes rotating CSRF material; do not persist it in reports.
  client.post('/api/auth/register',headers=token(),json=account)
  payload={'customer_name':'Synthetic Buyer','phone':'+70000000005','cake_code':'bento','size_cm':10,'items':[{'filling_code':'oreo','qty':1}]}
  pk=record('POST order',client.post('/api/orders',headers=token(),json=payload),201).json['order_id']
  record('GET saved order',client.get('/api/orders/'+str(pk)),200)
  record('Empty object',client.post('/api/orders',headers=token(),json={}),400)
  record('Malformed JSON',client.post('/api/orders',headers=token(),data='{bad',content_type='application/json'),400)
  record('Missing resource ID',client.get('/api/orders/99999'),404)
  record('User attempts admin action',client.put('/api/orders/'+str(pk),headers=token(),json={'status':'ready'}),403)
  record('CSRF missing',client.post('/api/orders',json=payload),403)
  record('Database download blocked',client.get('/sheker.db'),404)
  db=connect_db(app.config['DATABASE'])
  with db: db.execute("UPDATE users SET role='admin' WHERE email=?",(account['email'],))
  db.close()
  record('PUT order as admin',client.put('/api/orders/'+str(pk),headers=token(),json={'status':'ready'}),200)
  record('DELETE order as admin',client.delete('/api/orders/'+str(pk),headers=token()),204)
  record('Read deleted order',client.get('/api/orders/'+str(pk)),404)
 (out/'api-evidence.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf-8')
 print('Recorded',len(rows),'actual scenarios')
if __name__=='__main__': main()
