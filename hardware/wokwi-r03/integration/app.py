import os,json,time,threading,uuid,math,random,logging,hashlib
from pathlib import Path
from contextlib import asynccontextmanager
import sumolib,traci
from fastapi import FastAPI
from fastapi.responses import JSONResponse, FileResponse
D=Path(__file__).resolve().parent;M=D/'net_map.json';NET=D/'r03.net.xml'
MODE=os.getenv('PL_MODE','FIXED');CTRL=os.getenv('PL_CONTROL', 'ADAPTIVE' if MODE=='RUSH_HOUR' else MODE);H=.25
LOCK=threading.Lock();STOP=threading.Event();SNAP=None;AT=0;ERR='Starting'
HEADS=[f'J{i:02}{c}' for i in range(1,8) for c in 'AB']
def status(s):
 global SNAP,ERR
 with LOCK:SNAP=None;ERR=s
def publish(t,roads,heads,epoch,mh,synthetic,vehs,adjustments=0):
 global SNAP,AT
 data={'v':1,'layout':'R03','map':mh,'epoch':epoch,'seq':t,'step':t,'sim_s':round(t*H,2),'mode':MODE,'control':CTRL,'profile':'RUSH_HOUR' if MODE=='RUSH_HOUR' else 'BASE','roads':roads,'heads':heads,'synthetic':synthetic,'vehicles':vehs,'adjustments':adjustments}
 with LOCK:SNAP=data;AT=time.monotonic()
def loop():
 r=random.Random(17);con=None;epoch=uuid.uuid4().hex
 try:
  m=json.loads(M.read_text());mh=hashlib.sha256(M.read_bytes()).hexdigest()[:12];R=m['roads'];L=m['heads'];T=MODE=='TEST'
  if MODE not in ('FIXED','ADAPTIVE','RUSH_HOUR','TEST') or CTRL not in ('FIXED','ADAPTIVE','TEST') or (CTRL=='TEST' and not T):raise ValueError('Invalid PL_MODE/PL_CONTROL')
  if not T and (set(L)!=set(HEADS) or any(not v for v in R.values())):raise ValueError('Invalid map; see net_map.json')
  if T:
   for t in range(1,2**32):
    if STOP.wait(H):return
    publish(t,{k:'GYR'[(t//8+i)%3] for i,k in enumerate(R)},{k:4 if i%2==(t//8)%2 else 1 for i,k in enumerate(HEADS)},epoch,mh,True,0)
   return
  net=sumolib.net.readNet(str(NET));es=[e for e in net.getEdges() if e.allows('passenger') and e.getLength()>7]
  xs,ys=zip(*(e.getFromNode().getCoord() for e in es));xa,xb,ya,yb=min(xs),max(xs),min(ys),max(ys)
  def fringe(e):
   x,y=e.getFromNode().getCoord();return min(x-xa,xb-x,y-ya,yb-y)<150
  edgepool=[e for e in es if fringe(e)] or es;mid={e for x in R.values() for e in x};paths=[]
  for _ in range(900):
   a,b=r.sample(edgepool,2);ar=a.getFromNode().getCoord();br=b.getToNode().getCoord()
   if math.dist(ar,br)<440:continue
   path,_=net.getShortestPath(a,b,vClass='passenger')
   if path and len(path)>3:
    p=[e.getID() for e in path]
    if mid.intersection(p) and p not in paths:paths.append(p)
   if len(paths)>=60:break
  # Checked OSM detours add demo trips to the short Kurmangazy/Kerim side approaches.
  for extra in [
   ['-24041344#7','-24041344#6','1559917888#4','22576030#7','22576030#8','-928099276#0'],
   ['-1222741583#7','-1222741583#6','-1222741583#4','228168651#5','-1409740307','-1409740306#1','-1409740305#0','-1542816885']]:
   if extra not in paths and all(net.hasEdge(e) for e in extra):paths.append(extra)
  if not paths:raise ValueError('No feasible demo trips')
  traci.start([os.getenv('PL_SUMO','sumo'),'-n',str(NET),'--step-length',str(H),'--no-step-log','true','--no-warnings','true','--seed','17'],label='r03');con=traci.getConnection('r03')
  for i,p in enumerate(paths):con.route.add('p'+str(i),p)
  tlsids=set(con.trafficlight.getIDList());tls={a['tls'] for a in L.values()}
  for a in L.values():
   if a['tls'] not in tlsids or a['link']>=len(con.trafficlight.getRedYellowGreenState(a['tls'])):raise ValueError('Outdated link mapping')
  period=4 if MODE=='RUSH_HOUR' else 8;ts=born=adjustments=0;since=time.monotonic();cap={'r':1,'y':2,'Y':2,'g':4,'G':4,'u':3,'o':0,'O':0,'s':1}
  edges={x for uu in R.values() for x in uu}
  limits={e:net.getEdge(e).getSpeed() for e in edges}
  while not STOP.is_set():
   ts+=1
   if ts%period==1:
    con.vehicle.add('v'+str(born),'p'+str(born%len(paths)), depart='now',departLane='best');born+=1
   con.simulationStep()
   if CTRL=='ADAPTIVE' and ts%4==0:
    now=con.simulation.getTime()
    for k in tls:
     sm=[a for a in L.values() if a['tls']==k];state=con.trafficlight.getRedYellowGreenState(k)
     # Only modify remaining green; amber and all-red use the native programme.
     if any(c in 'yYu' for c in state) or not any(state[a['link']] in 'Gg' for a in sm):continue
     green={a['from_lane'] for a in sm if state[a['link']] in 'Gg'}
     red={a['from_lane'] for a in sm if state[a['link']]=='r'}-green
     g=sum(con.lane.getLastStepHaltingNumber(k) for k in green)
     w=sum(con.lane.getLastStepHaltingNumber(k) for k in red)
     spent=con.trafficlight.getSpentDuration(k); maxdur=con.trafficlight.getPhaseDuration(k)+8
     rem=con.trafficlight.getNextSwitch(k)-now
     if g==0 and w>=2 and spent>=12 and rem>=4:
      con.trafficlight.setPhaseDuration(k,1.0);adjustments+=1
     elif rem<=1 and g>w+1 and spent<maxdur:
      con.trafficlight.setPhaseDuration(k,min(2,maxdur-spent));adjustments+=1
   states={k:con.trafficlight.getRedYellowGreenState(k) for k in tls}
   hs={k:cap.get(states[a['tls']][a['link']],0) for k,a in L.items()}
   for j in range(1,8):
    aa,bb=f'J{j:02}A',f'J{j:02}B'
    if hs[aa]==hs[bb]==4:hs[aa]=hs[bb]=1
   ed={e:(con.edge.getLastStepVehicleNumber(e),con.edge.getLastStepMeanSpeed(e)) for e in edges}
   roads={}
   for k,uu in R.items():
    values=[max(0,min(1,ed[e][1]/limits[e])) for e in uu if ed[e][0]>0 and limits[e]>0]
    v=min(values,default=1);roads[k]='G' if v>=.70 else 'Y' if v>=.40 else 'R'
   publish(ts,roads,hs,epoch,mh,False,con.vehicle.getIDCount(),adjustments)
   STOP.wait(max(0,min(H,since+ts*H-time.monotonic())))
 except Exception as e:
  logging.getLogger('pixel-lane').exception('R03 runtime stopped');status(str(e))
 finally:
  if con is not None:
   try:con.close(False)
   except Exception:pass
@asynccontextmanager
async def life(app):
 STOP.clear();w=threading.Thread(target=loop,daemon=True);w.start()
 yield
 STOP.set();w.join(timeout=3)
app=FastAPI(lifespan=life)
@app.get('/api/hardware/v1/r03/frame')
def frame():
 with LOCK:
  q=SNAP;age=int((time.monotonic()-AT)*1000)
  if q is not None and age<=1000:return JSONResponse(dict(q,age_ms=age),headers={'Cache-Control':'no-store'})
 return JSONResponse({'state':'OFF','reason':'starting or stopped' if q is None else 'stale'},status_code=503,headers={'Cache-Control':'no-store'})

@app.get('/demo',include_in_schema=False)
def demo():
 return FileResponse(D/'demo.html',media_type='text/html',headers={'Cache-Control':'no-store'})
