import sys,struct,json,collections,re,hashlib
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
    return None,None
d=json.load(open("[REDACTED_PATH]"))
slide=int(d['collection_slide'],16); off,_=va2off(int(d['vtable'],16)+slide)
raw=list(struct.unpack_from('<483Q',data,off)); exp=[int(a,16)+slide for a,b in d['slots']]; fdiv=[int(b,16) for a,b in d['slots']]
dec=[base+(r&0xffffffff) for r in raw]; cdiv=[(r>>32)&0xffff for r in raw]
pure=[i for i,x in enumerate(dec) if any(n=='___cxa_pure_virtual' for m,n in sym.get(x,[]))]
print('collection pure_virtual slots',pure)
print('fixture slots == pure_target',[i for i,e in enumerate(exp) if e==int(d['pure_target'],16)+slide])
print('pure div match',sum(cdiv[i]==fdiv[i] for i in pure),'/',len(pure),'mismatch slots',[i for i in pure if cdiv[i]!=fdiv[i]])
print('nonpure div match',sum(cdiv[i]==fdiv[i] for i in range(483) if i not in pure),'/',483-len(pure))
# member distribution target match/mismatch by decoded member
for mn in sorted(set(sym[dec[i]][0][0] for i in range(483))):
    idx=[i for i in range(483) if sym[dec[i]][0][0]==mn]
    print('decoded member',mn,len(idx),'target match',sum(exp[i]==dec[i] for i in idx))
# extent: next defined symbol after ZTV in same segment
ztv=int(d['bindings']['__ZTV25IOMobileFramebufferLegacy'],16)+slide
cand=sorted(v for v in sym if v>ztv)
print('next symbol delta from ZTV',cand[0]-ztv,'name',sym[cand[0]],'483 slots+16 header=',16+483*8)
cand2=sorted(v for v in sym if v<ztv)
print('prev symbol delta',ztv-cand2[-1],sym[cand2[-1]])
# checks: 12 bytes hex equality (count only)
res=[]
for a,b in d['checks']:
    o,s=va2off(int(a,16)+slide); res.append(data[o:o+len(bytes.fromhex(b))]==bytes.fromhex(b) if o else None)
print('checks byte-pattern match',res, 'targets sym',[sym.get(int(a,16)+slide) for a,b in d['checks']])
# family_text vs member sections
m=members['com.apple.iokit.IOMobileGraphicsFamily']
ft=[int(x,16)+slide for x in d['family_text']]
for s in m.segments():
    for sec in s['sects']:
        if sec['addr']==ft[0] or sec['addr']+sec['size']==ft[1] or (sec['addr']<=ft[0]<sec['addr']+sec['size']):
            print('family_text in',s['name'],sec['name'],'start_eq',sec['addr']==ft[0],'end_eq',sec['addr']+sec['size']==ft[1],'size_eq_span',sec['size']==ft[1]-ft[0])
print('member segments',[(s['name'],[x['name'] for x in s['sects']]) for s in m.segments()])
# gMetaClass data: read 16 qwords, check instance_size presence as u32/u64
gm=int(d['bindings']['__ZN25IOMobileFramebufferLegacy10gMetaClassE'],16)+slide; o,s=va2off(gm); print('gMetaClass seg',s)
isz=int(d['instance_size'],16)
blob=data[o:o+256]
print('instance_size as u32 offsets in gMetaClass+256',[i for i in range(0,253,4) if struct.unpack_from('<I',blob,i)[0]==isz])
print('instance_size as u64 offsets',[i for i in range(0,249,8) if struct.unpack_from('<Q',blob,i)[0]==isz])
print('gMetaClass qwords nonzero count',sum(x!=0 for x in struct.unpack_from('<16Q',blob)))
# names suffix relationship
ok=0; tot=0; mism=[]
for k,(nm,sig) in d['names'].items():
    mm=re.fullmatch(r'opaque(\d+)_(\d+)',nm); i=int(mm.group(1)); suffix=int(mm.group(2)); tot+=1
    # guess suffix maybe something like diversity? print relation stats
    if suffix==fdiv[i]: ok+=1
    mism.append((i,suffix,fdiv[i],cdiv[i]))
print('names suffix==fixture diversity',ok,'/',tot,'slot range',min(x[0] for x in mism),max(x[0] for x in mism),'unique slots',len(set(x[0] for x in mism)))
print('names slots = 272..482?',sorted(x[0] for x in mism)==list(range(272,483)))
# suffix maybe ptrauth type discriminator hash of mangled? just check suffix bit length
print('suffix range bits',max(x[1] for x in mism).bit_length())
# methods: decoded symbol name semantic? Already. Count methods pure vs concrete
print('methods pure',[k for k,i in d['methods'].items() if i in pure])
print('methods concrete target match',sum(exp[i]==dec[i] for k,i in d['methods'].items() if i not in pure),'/',sum(i not in pure for i in d['methods'].values()))
# parent vtable
for n in ['__ZTV20IOMobileFramebuffer','__ZTV25IOMobileFramebufferLegacy']:
    print(n, [(mn,'present') for mn,v in byname.get(n,[])])
    if n in byname:
        v=byname[n][0][1]; nxt=sorted(x for x in sym if x>v)[0]; print(' extent to next sym',nxt-v,'slots if (extent-16)/8',(nxt-v-16)/8,'next',sym[nxt])
