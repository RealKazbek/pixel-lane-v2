import sys,xml.etree.ElementTree as E
from math import cos,radians
r=E.parse(sys.argv[1]).getroot(); x,y=76.890330,43.237476; sx=111320*cos(radians(y)); sy=111132
R=700
nodes={n.get('id'):n for n in r.findall('node')}
def inside(n):
 p=nodes[n];return abs((float(p.get('lon'))-x)*sx)<=R and abs((float(p.get('lat'))-y)*sy)<=R
modes=set('motorway motorway_link trunk trunk_link primary primary_link secondary secondary_link tertiary tertiary_link residential unclassified living_street'.split()); kept=[]; ids=set(); used=set()
for w in r.findall('way'):
 t={a.get('k'):a.get('v') for a in w.findall('tag')}; nd=w.findall('nd'); n=[a.get('ref') for a in nd]; ok=[i for i,z in enumerate(n) if z in nodes and inside(z)]
 if not ok or t.get('highway') not in modes or t.get('motor_vehicle',t.get('access')) in ('private','no') or not all(z in nodes for z in n):continue
 lo=max(0,min(ok)-1);hi=min(len(n),max(ok)+2)
 if hi-lo<2:continue
 for a in nd[:lo]+nd[hi:]:w.remove(a)
 used.update(n[lo:hi]);ids.add(w.get('id'));kept.append(w)
out=E.Element('osm',version='0.6',generator='PixelLane-R03');out.extend(nodes[i] for i in sorted(used,key=int));out.extend(kept)
for q in r.findall('relation'):
 t={a.get('k'):a.get('v') for a in q.findall('tag')}
 if t.get('type')!='restriction':continue
 if all((a.get('ref') in (used if a.get('type')=='node' else ids if a.get('type')=='way' else set())) for a in q.findall('member')):out.append(q)
E.ElementTree(out).write('west_motor.osm',encoding='utf-8',xml_declaration=True);print(len(used),len(ids))
