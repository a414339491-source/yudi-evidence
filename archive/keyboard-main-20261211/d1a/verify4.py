import sys,struct,json,collections
sys.path.insert(0,'[REDACTED_PATH]')
from macho import M
data=open('[REDACTED_PATH]','rb').read()
top=M(data); segs=top.segments(); base=min(s['vmaddr'] for s in segs if s['vmaddr'])
for s in segs: print(s['name'],'rel',hex(s['vmaddr']-base),'vmsize',hex(s['vmsize']),'filesize',hex(s['filesize']))
d=json.load(open("[REDACTED_PATH]"))
slide=int(d['collection_slide'],16)
def va2off(va):
    for s in segs:
        if s['vmaddr']<=va<s['vmaddr']+s['filesize']: return s['fileoff']+(va-s['vmaddr']),s['name']
off,seg=va2off(int(d['vtable'],16)+slide)
raw=list(struct.unpack_from('<483Q',data,off)); exp=[int(a,16)+slide for a,b in d['slots']]
decoded=[base+(r & 0xffffffff) for r in raw]
def segof(va):
    for s in segs:
        if s['vmaddr']<=va<s['vmaddr']+s['vmsize']: return s['name']
print('decoded segs',collections.Counter(segof(x) for x in decoded))
print('exp rel range',hex(min(e-base for e in exp)),hex(max(e-base for e in exp)))
print('decoded rel range',hex(min(x-base for x in decoded)),hex(max(x-base for x in decoded)))
diffs=[exp[i]-decoded[i] for i in range(483) if exp[i]!=decoded[i]]
print('mismatch',len(diffs),'diff unique',len(set(diffs)),'diff sign',collections.Counter(1 if x>0 else -1 for x in diffs))
print('diff most common counts only',collections.Counter(diffs).most_common(5))
# symbol start counts for decoded vs exp - need symbols
members={}
for cmd,sz,p in top.cmds:
    if cmd==0x80000035:
        vmaddr,fileoff=struct.unpack_from('<QQ',data,p+8); eo,res=struct.unpack_from('<II',data,p+24)
        members[data[p+eo:data.find(b'\0',p+eo)].decode()]=M(data,fileoff)
sym=collections.defaultdict(list)
for mn,m in members.items():
    for name,typ,sect,desc,val in m.symbols():
        if name and val and (typ&0xe): sym[val].append((mn,name))
print('decoded symbol starts',sum(x in sym for x in decoded),'exp',sum(x in sym for x in exp))
print('mismatch decoded symbol',sum(decoded[i] in sym for i in range(483) if exp[i]!=decoded[i]),'mismatch exp symbol',sum(exp[i] in sym for i in range(483) if exp[i]!=decoded[i]))
# examples names only for first mismatches
for i in range(483):
    if exp[i]!=decoded[i]:
        print('slot',i,'decoded_sym',sym.get(decoded[i]),'fixture_sym',sym.get(exp[i]))
        if i>30: break
# mismatch by slot range
for a,b in [(0,272),(272,483)]:
    print('range',a,b,'target match',sum(exp[i]==decoded[i] for i in range(a,b)),'/',b-a)
# methods slots
for k,i in d['methods'].items():
    print('method',k,'slot',i,'target_match',exp[i]==decoded[i],'div_match',((raw[i]>>32)&0xffff)==int(d['slots'][i][1],16),'decoded_sym',sym.get(decoded[i]),'fixture_sym',sym.get(exp[i]))
