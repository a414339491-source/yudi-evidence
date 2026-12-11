#!/usr/bin/env python3
import struct, re, sys, collections
sys.path.insert(0,'[REDACTED_PATH]')
# inline parse to avoid import side effects beyond reading
d=open('[REDACTED_PATH]','rb').read()
def cstr(o):
 e=d.find(b'\0',o); return d[o:e].decode('utf-8','replace')
def cmds(off):
 magic,cput,sub,ft,ncmds,sizeof,flags,res=struct.unpack_from('<IIIIIIII',d,off)
 o=off+32; out=[]
 for i in range(ncmds):
  cmd,sz=struct.unpack_from('<II',d,o); out.append((cmd,sz,o)); o+=sz
 return ft,out
entries=[]
_,cs=cmds(0)
for cmd,sz,o in cs:
 if cmd==0x80000035:
  vm,fo=struct.unpack_from('<QQ',d,o+8); so,=struct.unpack_from('<I',d,o+24); entries.append((cstr(o+so),vm,fo))
def symbols(off):
 ft,cs=cmds(off); syms=[]
 for cmd,sz,o in cs:
  if cmd==0x2: # LC_SYMTAB
   symoff,nsyms,stroff,strsize=struct.unpack_from('<IIII',d,o+8)
   for i in range(nsyms):
    n_strx,n_type,n_sect,n_desc,n_value=struct.unpack_from('<IBBhQ',d,symoff+i*16)
    if n_strx: syms.append((cstr(stroff+n_strx),n_type,n_value))
 return ft,syms,cs
if __name__=='__main__':
 for name,vm,fo in entries:
  ft,syms,cs=symbols(fo)
  print(f"{name} filetype={ft} syms={len(syms)} cmds={collections.Counter(hex(c) for c,s,o in cs)}")
