import struct,subprocess,pathlib,sys
D=pathlib.Path(__file__).parent
def be(*v): return b''.join(struct.pack('>I',x) for x in v)
def pad(b): return b+b'\0'*((-len(b))%4)
def make(start=0x90000000,end=0x90100000,ln=8,chosen=True,magic=0xD00DFEED,dup=False):
 strings=b'linux,initrd-start\0linux,initrd-end\0'; so=0; eo=len(b'linux,initrd-start\0')
 def prop(off,val):
  v=struct.pack('>Q',val) if ln==8 else struct.pack('>I',val) if ln==4 else b'\x00'*ln
  return be(3,ln,off)+pad(v)
 s=be(1)+pad(b'\0')
 if chosen:
  s+=be(1)+pad(b'chosen\0')+prop(so,start)+prop(eo,end)
  if dup: s+=prop(so,start)
  s+=be(2)
 s+=be(2,9)
 hdr_size=40; struct_off=hdr_size; strings_off=struct_off+len(s); total=strings_off+len(strings)
 hdr=be(magic,total,struct_off,strings_off,40,17,16,0,len(strings),len(s))
 return hdr+s+strings
cases={
 'valid8':(make(),1),'valid4':(make(ln=4),1),'badmagic':(make(magic=1),0),
 'nochosen':(make(chosen=False),0),'end_le':(make(end=0x90000000),0),
 'len5':(make(ln=5),0),'dup':(make(dup=True),0),
 'trunc':(make()[:60]+b'\0'*200,0)}
# trunc: header total larger than real struct content zeros -> token0 invalid likely
for n,(b,_) in cases.items(): (D/f'{n}.fdt').write_bytes(b)
print(' '.join(f"{n}:{e}:{len(b)}" for n,(b,e) in cases.items()))
