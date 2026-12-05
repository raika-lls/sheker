"""Exact assignment load durations against isolated disposable databases."""
import csv, json, os, platform, secrets, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
import psutil, requests
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports'/'load'; WORK=ROOT/'reports'/'load-work'
def main():
 OUT.mkdir(parents=True,exist_ok=True); WORK.mkdir(parents=True,exist_ok=True)
 metadata={'started_utc':datetime.now(timezone.utc).isoformat(),'python':sys.version,'os':platform.platform(),
  'logical_cpus':psutil.cpu_count(),'total_ram_mb':round(psutil.virtual_memory().total/1024**2),
  'server':'Waitress 8 threads, SQLite WAL; loopback 127.0.0.1',
  'workload':'4 catalog : 1 own orders : 1 checkout (POST, GET, demo payment); think time 0.3-0.8 s',
  'authentication':'one actual login before timed phase; shared synthetic buyer session; login throughput not measured',
  'cpu_definition':'server process CPU percent, 100% = one logical core; load generator excluded'}
 summaries=[]
 for users,seconds in [(5,60),(20,120),(50,180),(100,180)]:
  run=WORK/(str(users)+'-'+secrets.token_hex(3)); run.mkdir()
  credentials={'email':'load@example.test','password':secrets.token_urlsafe(20)+'1A'}
  cred=run/'credentials.json'; cred.write_text(json.dumps(credentials))
  server_log=(run/'server.log').open('w',encoding='utf-8')
  server=subprocess.Popen([sys.executable,'-m','scripts.serve_lab','--database',str(run/'lab.db'),'--credentials',str(cred)],cwd=ROOT,stdout=server_log,stderr=subprocess.STDOUT)
  load=None
  try:
   base='http://127.0.0.1:5058'
   with requests.Session() as s:
    for _ in range(100):
     try:
      initial=s.get(base+'/api/auth/session',timeout=2)
      if initial.status_code==200: break
     except requests.RequestException: pass
     time.sleep(.2)
    else: raise RuntimeError('Server did not start')
    r=s.post(base+'/api/auth/login',json=credentials,headers={'X-CSRF-Token':initial.json()['csrf_token']},timeout=10); r.raise_for_status()
    env=dict(os.environ,LOAD_SESSION=s.cookies.get('session'),LOAD_CSRF=r.json()['csrf_token'],PYTHONUTF8='1')
   prefix=OUT/f'users-{users}'
   log=Path(str(prefix)+'.log').open('w',encoding='utf-8')
   args=[sys.executable,'-m','locust','-f','load/locustfile.py','--headless','--host',base,'-u',str(users),'-r',str(users),'--run-time',str(seconds)+'s','--stop-timeout','15','--csv',str(prefix),'--csv-full-history','--html',str(prefix)+'.html','--only-summary']
   print(f'START {users} users / {seconds} seconds',flush=True)
   load=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
   proc=psutil.Process(server.pid); tracked={p.pid:p for p in [proc]+proc.children(recursive=True)}
   for p in tracked.values(): p.cpu_percent()
   samples=[]; started=time.monotonic()
   while load.poll() is None:
    time.sleep(1)
    for p in proc.children(recursive=True):
     if p.pid not in tracked: tracked[p.pid]=p; p.cpu_percent()
    active=[p for p in tracked.values() if p.is_running()]
    samples.append({'elapsed_s':round(time.monotonic()-started,2),'cpu_percent':sum(p.cpu_percent() for p in active),'rss_mb':round(sum(p.memory_info().rss for p in active)/1024**2,2)})
   log.close()
   with Path(str(prefix)+'-resources.csv').open('w',newline='',encoding='utf-8') as f:
    writer=csv.DictWriter(f,fieldnames=['elapsed_s','cpu_percent','rss_mb']); writer.writeheader(); writer.writerows(samples)
   if load.returncode: raise RuntimeError(f'Locust failed: see {prefix}.log')
   with Path(str(prefix)+'_stats.csv').open(encoding='utf-8') as f: total=next(row for row in csv.DictReader(f) if row['Name']=='Aggregated')
   summaries.append({'users':users,'duration_s':seconds,'requests':int(total['Request Count']),'failures':int(total['Failure Count']),
    'average_ms':float(total['Average Response Time']),'p95_ms':float(total['95%']),'rps':float(total['Requests/s']),
    'cpu_avg':round(sum(s['cpu_percent'] for s in samples)/len(samples),2),'cpu_max':max(s['cpu_percent'] for s in samples),'rss_max_mb':max(s['rss_mb'] for s in samples)})
   print('DONE '+json.dumps(summaries[-1]),flush=True)
   (OUT/'summary.json').write_text(json.dumps({'environment':metadata,'scenarios':summaries},indent=2,ensure_ascii=False),encoding='utf-8')
  finally:
   if load and load.poll() is None: load.terminate(); load.wait(timeout=15)
   for child in psutil.Process(server.pid).children(recursive=True): child.terminate()
   server.terminate(); server.wait(timeout=15); server_log.close()
 print('All four prescribed scenarios completed.',flush=True)
if __name__=='__main__': main()
