import sys,struct,json,collections
sys.path.insert(0,'[REDACTED_PATH]')
from macho import M
data=open('[REDACTED_PATH]','rb').read()
top=M(data); members={}
for cmd,sz,p in top.cmds:
    if cmd==0x80000035:
        vmaddr,fileoff=struct.unpack_from('<QQ',data,p+8); eo,res=struct.unpack_from('<II',data,p+24)
        name=data[p+eo:data.find(b'\0',p+eo)].decode(); members[name]=M(data,fileoff)
sym_by_name={}; sym_by_val=collections.defaultdict(list); total=0; defined=0
for mn,m in members.items():
    for name,typ,sect,desc,val in m.symbols():
        total+=1
        if name and val and (typ & 0x0e)!=0: # not N_UNDF
            defined+=1; sym_by_name.setdefault(name,[]).append((mn,val,typ)); sym_by_val[val].append((mn,name))
print('members',len(members),'symbols total',total,'defined',defined,'unique names',len(sym_by_name),'unique vals',len(sym_by_val))
d=json.load(open("[REDACTED_PATH]"))
slide=int(d['collection_slide'],16)
for label,adj in [('as-is',0),('plus_slide',slide),('minus_slide',-slide)]:
    hits=[k for k,v in d['bindings'].items() if int(v,16)+adj in sym_by_val]
    print(label,len(hits),'/20')
# detail per binding with plus_slide: field name, matched symbol names (names only)
for k,v in d['bindings'].items():
    print(k,'->',sym_by_val.get(int(v,16)+slide,[]))
print('vtable fixture +slide in vals', int(d['vtable'],16)+slide in sym_by_val, sym_by_val.get(int(d['vtable'],16)+slide))
print('vtable binding == fixture vtable', d['bindings']['__ZTV25IOMobileFramebufferLegacy']==d['vtable'])
print('delta fixture_vtable - ZTV (bytes)', int(d['vtable'],16)-int(d['bindings']['__ZTV25IOMobileFramebufferLegacy'],16))
print('pure_target+slide',sym_by_val.get(int(d['pure_target'],16)+slide))
print('family_text in vals',[int(x,16)+slide in sym_by_val for x in d['family_text']], 'span', int(d['family_text'][1],16)-int(d['family_text'][0],16))
print('checks targets in vals',sum(int(a,16)+slide in sym_by_val for a,b in d['checks']),'/6')
print('kernelcache_sha matches collection?', d['kernelcache_sha256']=='52d6e3af4ba44197eef518b64f732354a86dd3875124caa735177d1005890b7f')
# slots target symbol start count
print('slots target+slide is defined symbol start',sum(int(a,16)+slide in sym_by_val for a,b in d['slots']),'/483')
import pickle
# save symbol val set? local controlled - avoid; just recompute in later scripts
