import sys,struct,json,collections
sys.path.insert(0,'[REDACTED_PATH]')
from macho import M
data=open('[REDACTED_PATH]','rb').read()
top=M(data); segs=top.segments(); base=min(s['vmaddr'] for s in segs if s['vmaddr'])
members={}
for cmd,sz,p in top.cmds:
    if cmd==0x80000035:
        vmaddr,fileoff=struct.unpack_from('<QQ',data,p+8); eo,res=struct.unpack_from('<II',data,p+24)
        members[data[p+eo:data.find(b'\0',p+eo)].decode()]=M(data,fileoff)
sym=collections.defaultdict(list); byname={}
for mn,m in members.items():
    for name,typ,sect,desc,val in m.symbols():
        if name and val and (typ&0xe): sym[val].append((mn,name)); byname.setdefault(name,[]).append((mn,val))
def va2off(va):
    for s in segs:
        if s['vmaddr']<=va<s['vmaddr']+s['filesize']: return s['fileoff']+(va-s['vmaddr']),s['name']
d=json.load(open("[REDACTED_PATH]")); slide=int(d['collection_slide'],16)
off,_=va2off(int(d['vtable'],16)+slide); raw=list(struct.unpack_from('<483Q',data,off))
dec=[base+(r&0xffffffff) for r in raw]; cdiv=[(r>>32)&0xffff for r in raw]; fdiv=[int(b,16) for a,b in d['slots']]
pure=[318,320,361,362,428,429,462,463,470]
print('pure collection diversity unique',len(set(cdiv[i] for i in pure)),'fixture unique',len(set(fdiv[i] for i in pure)))
print('mismatch 4: fixture div appears elsewhere in collection slots?',[(i, fdiv[i] in cdiv) for i in [318,320,361,362]])
print('addrDiv bit48 all',collections.Counter((r>>48)&1 for r in raw),'key',collections.Counter((r>>49)&3 for r in raw),'next',collections.Counter((r>>51)&0xfff for r in raw),'top',collections.Counter(r>>63 for r in raw))
# chain next: stride encoding 2 = 8 bytes? slot with next 0/8
print('next!=2 slots',[(i,(raw[i]>>51)&0xfff) for i in range(483) if ((raw[i]>>51)&0xfff)!=2])
# parent vtable
for n in ['__ZTV19IOMobileFramebuffer','__ZTV9IOService','__ZTV8OSObject']:
    if n not in byname: print(n,'absent'); continue
    v=byname[n][0][1]; nxt=sorted(x for x in sym if x>v)[0]
    print(n,'extent',nxt-v,'(extent-16)/8',(nxt-v-16)/8,'next',[x[1] for x in sym[nxt]])
v=byname['__ZTV19IOMobileFramebuffer'][0][1]; o,_=va2off(v+16)
nxt=sorted(x for x in sym if x>v)[0]; n=(nxt-v-16)//8
praw=list(struct.unpack_from(f'<{n}Q',data,o)); pdec=[base+(r&0xffffffff) if r else 0 for r in praw]; pdiv=[(r>>32)&0xffff for r in praw]
print('parent qwords',n,'nonzero',sum(r!=0 for r in praw),'trailing zeros',len(praw)-max(i for i,r in enumerate(praw) if r)-1 if any(praw) else None)
k=min(n,483)
print('parent vs legacy same target first',k,sum(pdec[i]==dec[i] for i in range(k)),'same diversity',sum(pdiv[i]==cdiv[i] for i in range(k)))
print('first 272 diversity same',sum(pdiv[i]==cdiv[i] for i in range(min(272,k))),'target same',sum(pdec[i]==dec[i] for i in range(min(272,k))))
if n>272: print('272.. parent end diversity same',sum(pdiv[i]==cdiv[i] for i in range(272,k)),'/',k-272)
# legacy extent trailing
print('legacy slot483 (484th qword) zero?', struct.unpack_from('<Q',data,off+483*8)[0]==0)
# offset sanity (no values in output except counts)
isz=int(d['instance_size'],16)
for g in ['display','request','notify']:
    vals=d[g]; print(g,'n',len(vals),'all >=0',all(v>=0 for v in vals.values()),'8-aligned',sum(v%8==0 for v in vals.values()),'4-aligned',sum(v%4==0 for v in vals.values()),'unique',len(set(vals.values())),'max<instance_size',max(vals.values())<isz if g=='display' else 'n/a')
print('display offsets within instance',sum(0<=v<isz for v in d['display'].values()),'/10')
print('prototypes=methods keys',set(d['prototypes'])==set(d['methods']),'pure in prototypes =0 count',sum(v.rstrip().endswith('=0') for v in d['prototypes'].values()))
print('prototype =0 fields',[k for k,v in d['prototypes'].items() if v.rstrip().endswith('=0')])
print('leaves',d['leaves'],'caller_diversity',d['caller_diversity'])
# bindings member counts
print('bindings members',collections.Counter(sym[int(v,16)+slide][0][0] for v in d['bindings'].values()))
# kernel mismatch diff constancy
exp=[int(a,16)+slide for a,b in d['slots']]; diffs=[exp[i]-dec[i] for i in range(483) if exp[i]!=dec[i]]
print('kernel target diffs unique',len(set(diffs)),'of',len(diffs),'all fixture higher',all(x>0 for x in diffs))
# IOSurface/IOAV bindings exact implies those members same placement; kernel different
# gMetaClass section
m=members['com.apple.iokit.IOMobileGraphicsFamily']; gm=int(d['bindings']['__ZN25IOMobileFramebufferLegacy10gMetaClassE'],16)+slide
for s in m.segments():
    for sec in s['sects']:
        if sec['addr']<=gm<sec['addr']+sec['size']: print('gMetaClass section',s['name'],sec['name'])
