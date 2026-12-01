import os, uuid
from locust import HttpUser, task, between
class Buyer(HttpUser):
 wait_time=between(.3,.8)
 def on_start(self):
  self.client.cookies.set('session',os.environ['LOAD_SESSION'])
  self.client.headers['X-CSRF-Token']=os.environ['LOAD_CSRF']
 @task(4)
 def browse(self): self.client.get('/api/fillings')
 @task(1)
 def orders(self): self.client.get('/api/orders')
 @task(1)
 def checkout(self):
  data={'customer_name':'Load Buyer','phone':'+70000000004','cake_code':'bento','size_cm':10,'items':[{'filling_code':'oreo','qty':1}]}
  with self.client.post('/api/orders',json=data,headers={'Idempotency-Key':uuid.uuid4().hex},catch_response=True) as r:
   if r.status_code!=201: r.failure('Order creation failed'); return
   pk=r.json()['order_id']
  self.client.get('/api/orders/'+str(pk),name='/api/orders/[id]')
  self.client.post('/api/orders/'+str(pk)+'/payment',json={'method':'Kaspi'},name='/api/orders/[id]/payment')
