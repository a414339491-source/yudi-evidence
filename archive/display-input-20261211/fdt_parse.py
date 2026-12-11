import struct,sys
d=open(sys.argv[1],'rb').read()
magic,total,off_struct,off_strings,off_rsv,ver,last,bootcpu,sz_strings,sz_struct=struct.unpack('>10I',d[:40])
print(hex(magic),total,ver,sz_struct,sz_strings)
def cstr(o):
 e=d.index(b'\0',o); return d[o:e].decode('utf-8','replace')
pos=off_struct; path=[]; nodes={}
while pos<off_struct+sz_struct:
 tok,=struct.unpack('>I',d[pos:pos+4]); pos+=4
 if tok==1:
  name=cstr(pos); pos+=len(name)+1; pos=(pos+3)&~3; path.append(name); nodes.setdefault('/'.join(path),{})
 elif tok==2: path.pop()
 elif tok==3:
  ln,noff=struct.unpack('>2I',d[pos:pos+8]); pos+=8; val=d[pos:pos+ln]; pos+=ln; pos=(pos+3)&~3
  nodes['/'.join(path)][cstr(off_strings+noff)]=val
 elif tok==9: break
def show(p):
 print('\n==',p)
 for k,v in nodes.get(p,{}).items():
  try: s=v.rstrip(b'\0').decode(); ok=all(32<=ord(c)<127 or c=='\0' for c in s)
  except: ok=False
  cells=' '.join(hex(x) for x in struct.unpack('>%dI'%(len(v)//4),v[:len(v)//4*4])) if len(v)%4==0 and v else ''
  print(f"  {k} len={len(v)} str={s!r}" if ok and v else f"  {k} len={len(v)} cells=[{cells}] hex={v.hex()[:120]}")
for p in nodes:
 if any(x in p for x in ['fragment@29','fragment@35','fragment@39','fragment@48']) and '__fixups__' not in p and '__local' not in p:
  show(p)
print('\n-- fixups keys relevant')
for p,props in nodes.items():
 if 'fixup' in p:
  for k,v in props.items():
   if any(x in k+v.decode('utf-8','replace') for x in ['nanosic','fragment@39','fragment@48','fragment@35','fragment@29','dwc3','i2c']):
    print(p,k,v.rstrip(b'\0'))
