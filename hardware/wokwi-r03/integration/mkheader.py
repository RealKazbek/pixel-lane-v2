import sys,hashlib,json
from pathlib import Path
p=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../layout.json');d=json.loads(p.read_text())
q=Path('net_map.json');assert json.loads(q.read_text())['layout_sha']==hashlib.sha256(p.read_bytes()).hexdigest()
h=hashlib.sha256(q.read_bytes()).hexdigest()[:12]; pos=[set() for _ in range(3)];zones=[];masks=[]
for z in d['pieces']:
 b='ABC'.index(z['chain']);s=z['rgb_address_start'];n=z['rgb_addresses'];r=set(range(s,s+n))
 assert not(r&pos[b]);pos[b]|=r
 zones.append('{'+json.dumps(z['id'])+f',{b},{s},{n}'+'}')
 for a,e,_ in z['mask_ranges']:
  assert 0<=a<e<=z['pixels']
  masks.append('{'+f'{b},{s+2*a},{2*(e-a)}'+'}')
for a in pos:assert a==set(range(len(a)))
f=Path('../src/layout.h');f.parent.mkdir(parents=True,exist_ok=True)
f.write_text('#pragma once\n' + ''.join('#define N_'+k+' '+str(len(v))+'\n' for k,v in zip('ABC',pos))+'#define PL_MAP '+json.dumps(h)+'\nstruct Zone {const char *id; uint8_t branch; uint16_t start,len;};\nstatic const Zone z[] = {'+',\n'.join(zones)+'};\nstruct Mask {uint8_t branch; uint16_t start,len;};\nstatic const Mask masks[] = {'+',\n'.join(masks)+'};\n')
