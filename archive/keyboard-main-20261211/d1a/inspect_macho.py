import sys,struct,collections
sys.path.insert(0,'[REDACTED_PATH]')
from macho import M
data=open('[REDACTED_PATH]','rb').read()
m=M(data)
print(hex(m.magic),hex(m.cpu),hex(m.sub),m.ftype,'ncmds',m.ncmds)
print('cmds',collections.Counter(hex(c) for c,s,p in m.cmds))
print('segments',[(s['name'],s['nsects']) for s in m.segments()])
for cmd,sz,p in m.cmds:
    if cmd==0x80000035:
        vmaddr,fileoff=struct.unpack_from('<QQ',data,p+8)
        entry_id_off,res=struct.unpack_from('<II',data,p+24)
        e=data.find(b'\0',p+entry_id_off); name=data[p+entry_id_off:e].decode()
        print('FILESET',name,'fileoff_nonzero',bool(fileoff))
