from pathlib import Path
import re,sys,json,math,hashlib,xml.etree.ElementTree as ET
import sumolib
from pyproj import Transformer
D=Path(__file__).resolve().parent
L=Path(sys.argv[1]) if len(sys.argv)>1 else D.parent/'layout.json'
d=json.loads(L.read_text());n=sumolib.net.readNet(str(D/'r03.net.xml'),withPrograms=True);osm=ET.parse(D/'west_motor.osm').getroot()
W={a.get('id'):{b.get('k'):b.get('v') for b in a.findall('tag')} for a in osm.findall('way')}
proj='+proj=tmerc +lat_0=43.25 +lon_0=76.92 +k=1 +ellps=WGS84 +units=m'; f=Transformer.from_crs(4326,proj,always_xy=True);inv=Transformer.from_crs(proj,4326,always_xy=True);cx,cy=f.transform(76.890330,43.237476)
def way(e):
 k=re.match(r'-?(\d+)',e.getID());return k.group(1) if k else ''
def name(e):
 t=W.get(way(e),{});return t.get('name:ru',t.get('name',e.getName() or ''))
def vec(a,b):
 x,y=b[0]-a[0],b[1]-a[1];z=math.hypot(x,y);return (x/z,y/z) if z>0 else (0,0)
def close(p,a,b):
 x,y=b[0]-a[0],b[1]-a[1];u=max(0,min(1,((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y))) if x*x+y*y else 0;return math.dist(p,(a[0]+u*x,a[1]+u*y))
def near(p,e):
 s=e.getShape();return min(close(p,a,b) for a,b in zip(s,s[1:]))
def roadxy(q):return n.convertLonLat2XY(*inv.transform(cx+(q[0]-300)*1.5,cy+(300-q[1])*1.5))
E=[e for e in n.getEdges() if e.allows('passenger') and len(e.getShape())>1]
roads={};miss=[]
for p in d['pieces']:
 a,b=map(roadxy,p['xy_mm']);u=vec(a,b)
 wayids=set(map(str,p['source_way_ids'])); k=p['road']
 candidates=[e for e in E if way(e) in wayids or name(e)==k]
 def score(e,q):
  s=e.getShape();v=vec(s[0],s[-1]);return near(q,e)+(0 if u[0]*v[0]+u[1]*v[1]>.55 else 1000)
 ee=[]
 if candidates:
  for t in [.12,.30,.5,.70,.88]:
   q=(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]));e=min(candidates,key=lambda v:score(v,q))
   if score(e,q)<42 and e.getID() not in ee:ee.append(e.getID())
 if not ee:miss.append(p['id'])
 roads[p['id']]=ee
lights={};used=set();bad=[]
for j in d['junctions']:
 q=n.convertLonLat2XY(*j['lon_lat']);best=[]
 for tls in n.getTrafficLights():
  if tls.getID() in used:continue
  cs=[(a,b,i) for a,b,i in tls.getConnections() if a.getEdge().allows('passenger')]
  if not set(j['roads'])<={name(a.getEdge()) for a,b,i in cs}:continue
  dist=min(math.dist(q,a.getShape()[-1]) for a,b,i in cs)
  if dist<=38:best.append((dist,tls.getID(),cs))
 if not best:bad.append(j['id']);continue
 _,key,cs=min(best,key=lambda t:t[:2]);used.add(key)
 for suffix,axis in zip('AB',(0,1)):
  def good(c):
   a=c[0].getShape();v=vec(a[-2],a[-1]);return abs(v[axis])>=abs(v[1-axis])
  def score(c):
   a,b,_=c;aa=a.getShape();bb=b.getShape();u,v=vec(aa[-2],aa[-1]),vec(bb[0],bb[1]);return (name(a.getEdge())==name(b.getEdge()),u[0]*v[0]+u[1]*v[1],-math.dist(q,aa[-1]))
  cc=sorted((c for c in cs if good(c)),key=score,reverse=True)
  if not cc:bad.append((j['id'],suffix));continue
  a,b,i=cc[0]
  lights[j['id']+suffix]={'tls':key,'link':i,'from_lane':a.getID(),'to_lane':b.getID(),'road':name(a.getEdge()),'osm_node':j['osm_node']}
res={'layout_sha':hashlib.sha256(L.read_bytes()).hexdigest(),'roads':roads,'heads':lights,'missing_roads':miss,'missing_heads':bad}
(D/'net_map.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
print('roads:',len(roads)-len(miss),'/',len(roads),'; heads:',len(lights),'/14; missing:',miss,bad)
if miss or len(lights)!=14:sys.exit(2)
