"""Checks each actual app mode via HTTP; no mocked simulation."""
import os,sys,time,json,subprocess,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
m=json.loads((P/'net_map.json').read_text());cases={}
for i,mode in enumerate(('FIXED','ADAPTIVE','RUSH_HOUR','TEST')):
 port=18793+i;env=dict(os.environ,PL_MODE=mode)
 env.pop('PL_CONTROL',None)
 p=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=P,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 try:
  old=None;seen=0;end=time.monotonic()+31;vehs=0
  while seen<12 and time.monotonic()<end:
   try:
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/hardware/v1/r03/frame',timeout=1.2) as r:data=json.load(r)
   except (OSError,ValueError):time.sleep(.15);continue
   if old==data['seq']:time.sleep(.1);continue
   assert old is None or data['seq']>old
   assert set(data['roads'])==set(m['roads'])
   assert set(data['heads'])==set(m['heads'])
   assert all(v in 'GYR' for v in data['roads'].values())
   assert all(v in range(5) for v in data['heads'].values())
   assert all((data['heads'][f'J{j:02}A'],data['heads'][f'J{j:02}B'])!=(4,4) for j in range(1,8))
   assert data['synthetic']==(mode=='TEST') and data['age_ms']<=1000 and data['mode']==mode
   old=data['seq'];seen+=1;vehs=max(vehs,data['vehicles'])
   time.sleep(.22)
  assert seen==12, (mode,seen)
  if mode!='TEST':assert vehs>0,(mode,vehs)
  cases[mode]={'distinct_frames':seen,'mapped_road_zones':len(m['roads']),'signal_heads':len(m['heads']),'vehicles_seen':vehs,'synthetic':mode=='TEST'}
  print(mode,cases[mode],flush=True)
  if mode=='FIXED':(P/'example_real_frame.json').write_text(json.dumps(data,indent=2))
 except BaseException:
  p.terminate();print(p.communicate(timeout=6)[0]);raise
 finally:
  if p.poll() is None:
   p.terminate()
   try:p.communicate(timeout=6)
   except subprocess.TimeoutExpired:p.kill();p.communicate()
(P/'smoke_result.json').write_text(json.dumps(cases,indent=2))
