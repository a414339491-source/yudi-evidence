# Standard Mach-O 64 fileset symbol reader (LC_FILESET_ENTRY=0x80000035, LC_SYMTAB=2)
import struct, bisect, sys
D=open('[REDACTED_PATH]','rb').read()
def load_cmds(base):
    ncmds,=struct.unpack_from('<I',D,base+16); off=base+32
    for _ in range(ncmds):
        cmd,size=struct.unpack_from('<II',D,off); yield cmd,off; off+=size
def cstr(o): return D[o:D.find(b'\0',o)].decode(errors='replace')
SYMS=[]; BYNAME={}
for cmd,o in load_cmds(0):
    if cmd!=0x80000035: continue
    fo,=struct.unpack_from('<Q',D,o+16); nameoff,=struct.unpack_from('<I',D,o+24); owner=cstr(o+nameoff)
    for c2,o2 in load_cmds(fo):
        if c2!=2: continue
        symoff,nsyms,stroff,_=struct.unpack_from('<IIII',D,o2+8)
        for i in range(nsyms):
            n_strx,n_type,_,_,n_value=struct.unpack_from('<IBBHQ',D,symoff+i*16)
            if n_value and n_strx:
                nm=cstr(stroff+n_strx); SYMS.append((n_value,nm,owner)); BYNAME.setdefault(nm,[]).append((n_value,owner))
SYMS.sort()
def sym(a):
    a=0xfffffff000000000|(a&0xffffffff) if (a&0xffffffff)>0x7000000 and (a>>32)!=0xfffffff0 else a
    i=bisect.bisect_right(SYMS,(a,'\uffff','\uffff'))-1
    if i<0 or a-SYMS[i][0]>0x20000: return '?'
    return f"{SYMS[i][1]}+{hex(a-SYMS[i][0])}[{SYMS[i][2]}]"
if __name__=='__main__':
    print('symbols',len(SYMS))
    for n in sys.argv[1:]:
        print(n,[(hex(v),o) for v,o in BYNAME.get(n,[])])
