import sys,struct,json,collections
sys.path.insert(0,'[REDACTED_PATH]')
from macho import M
data=open('[REDACTED_PATH]','rb').read()
top=M(data); segs=top.segments()
def va2off(va):
    for s in segs:
        if s['vmaddr']<=va<s['vmaddr']+s['filesize']: return s['fileoff']+(va-s['vmaddr']),s['name']
d=json.load(open("[REDACTED_PATH]"))
slide=int(d['collection_slide'],16); off,seg=va2off(int(d['vtable'],16)+slide)
raw=list(struct.unpack_from('<483Q',data,off)); exp=[int(a,16)+slide for a,b in d['slots']]; div=[int(b,16) for a,b in d['slots']]
base=min(s['vmaddr'] for s in segs if s['vmaddr'])
for bits in range(24,34):
    mask=(1<<bits)-1
    print('low',bits,'vs exp-base',sum((r&mask)==((e-base)&mask) for r,e in zip(raw,exp)), 'vs (exp-base)>>2',sum((r&mask)==(((e-base)>>2)&mask) for r,e in zip(raw,exp)))
print('bits30-31',collections.Counter((r>>30)&3 for r in raw))
print('bits48',collections.Counter((r>>48)&1 for r in raw),'49-50',collections.Counter((r>>49)&3 for r in raw),'51-62',collections.Counter((r>>51)&0xfff for r in raw),'63',collections.Counter(r>>63 for r in raw))
print('div mismatch slots',[i for i,(r,dv) in enumerate(zip(raw,div)) if ((r>>32)&0xffff)!=dv])
# For target: try decode target30 as offset, compare segment etc. Mismatch slots low30?
mask=(1<<30)-1
mm=[i for i,(r,e) in enumerate(zip(raw,exp)) if (r&mask)!=((e-base)&mask)]
print('target30 mismatch count',len(mm),'slots',mm[:30])
# check exp-base magnitude fits 30?
print('exp-base max bits',max(e-base for e in exp).bit_length(),'min>=0',min(e-base for e in exp)>=0)
# maybe target is offset from __TEXT vmaddr but exp in __TEXT_EXEC high? Segments ranges names only: classify exp
def segof(va):
    for s in segs:
        if s['vmaddr']<=va<s['vmaddr']+s['vmsize']: return s['name']
    return None
print('exp segs',collections.Counter(segof(e) for e in exp))
print('mismatch exp segs',collections.Counter(segof(exp[i]) for i in mm))
print('match exp segs',collections.Counter(segof(e) for i,e in enumerate(exp) if i not in set(mm)))
# bits30-31 by seg
for name in set(segof(e) for e in exp):
    print(name,'cacheLevel bits30-31',collections.Counter((raw[i]>>30)&3 for i,e in enumerate(exp) if segof(e)==name))
# next stride: values
# pre/post vtable: next slot after 483?
post=struct.unpack_from('<4Q',data,off+483*8); print('post zero',[x==0 for x in post],'post topbit',[x>>63 for x in post])
