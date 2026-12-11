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
        if s['vmaddr']<=va<s['vmaddr']+s['filesize']: return s['fileoff']+(va-s['vmaddr'])
d=json.load(open("[REDACTED_PATH]")); slide=int(d['collection_slide'],16)
raw=list(struct.unpack_from('<483Q',data,va2off(int(d['vtable'],16)+slide))); dec=[base+(r&0xffffffff) for r in raw]; cdiv=[(r>>32)&0xffff for r in raw]
for n in ['__ZTV9IOService','__ZTV19IOMobileFramebuffer']:
    v=byname[n][0][1]; nxt=sorted(x for x in sym if x>v)[0]; q=(nxt-v-16)//8
    r=list(struct.unpack_from(f'<{q}Q',data,va2off(v+16))); slots=max(i for i,x in enumerate(r) if x)+1
    print(n,'qwords',q,'nonzero slots',slots,'trailing zero',q-slots,
      'div same as legacy',sum(((r[i]>>32)&0xffff)==cdiv[i] for i in range(slots)),'/',slots,
      'target same',sum(base+(r[i]&0xffffffff)==dec[i] for i in range(slots)))
    print(' div mismatch slots',[i for i in range(slots) if ((r[i]>>32)&0xffff)!=cdiv[i]])
# chain validation: page chain starts? next stride 2*4=8, slot422 next0 = page end?
off=va2off(int(d['vtable'],16)+slide)
print('vtable file off mod 16384',off%16384,'slot422 off mod16384',(off+422*8)%16384,'slot423',(off+423*8)%16384)
# fixture methods names vs decoded symbol: concrete 17 all IOMobile Legacy class?
pure=[318,320,361,362,428,429,462,463,470]
print('concrete methods decoded in Legacy class',sum('IOMobileFramebufferLegacy' in sym[dec[i]][0][1] for k,i in d['methods'].items() if i not in pure))
print('cancelSwapsAfterTimeout prototype pure?',d['prototypes']['cancelSwapsAfterTimeout'])
v=byname['__ZTV19IOMobileFramebuffer'][0][1]
r=list(struct.unpack_from('<379Q',data,va2off(v+16)))
fdiv=[int(b,16) for a,b in d['slots']]
print('4 mismatch fixture==parent diversity',[(i,fdiv[i]==((r[i]>>32)&0xffff)) for i in [318,320,361,362]])
print('fixture div vs parent first379',sum(fdiv[i]==((r[i]>>32)&0xffff) for i in range(379)))
