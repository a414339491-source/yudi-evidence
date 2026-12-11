import sys,struct
sys.path.insert(0,'[REDACTED_PATH]')
from k2_xref import va2off,symat,d,sx
start=int(sys.argv[1],16); end=int(sys.argv[2],16)
conds='eq ne cs cc mi pl vs vc hi ls ge lt gt le al nv'.split()
for va in range(start,end,4):
 w,=struct.unpack_from('<I',d,va2off(va)); s=None
 if (w&0xff000010)==0x54000000: s=f"b.{conds[w&15]} {va+(sx((w>>5)&0x7ffff,19)<<2):#x}"
 elif (w&0x7e000000)==0x34000000: s=f"{'cbnz' if w>>24&1 else 'cbz'} {'x' if w>>31 else 'w'}{w&31} {va+(sx((w>>5)&0x7ffff,19)<<2):#x}"
 elif (w&0x7e000000)==0x36000000: s=f"{'tbnz' if w>>24&1 else 'tbz'} x{w&31} #{((w>>26&1)<<5)|(w>>19&31)} {va+(sx((w>>5)&0x3fff,14)<<2):#x}"
 elif (w&0xfc000000)==0x94000000: s=f"BL {symat(va+(sx(w&0x3ffffff,26)<<2))}"
 elif (w&0xfc000000)==0x14000000: s=f"B {va+(sx(w&0x3ffffff,26)<<2):#x}"
 elif (w&0xfffffc1f)==0xd61f0000: s=f"blr x{(w>>5)&31}"
 elif (w&0xfffffc1f)==0xd65f0000: s='ret'
 elif (w&0xffc00000)==0xf9400000: s=f"ldr x{w&31},[x{(w>>5)&31},#{((w>>10)&0xfff)*8}]"
 elif (w&0xffc00000)==0xb9400000: s=f"ldr w{w&31},[x{(w>>5)&31},#{((w>>10)&0xfff)*4}]"
 elif (w&0x7f800000)==0x52800000: s=f"mov {'x' if w>>31 else 'w'}{w&31},#{(w>>5)&0xffff}"
 elif (w&0xff000000)==0xaa000000: s=f"mov x{w&31},x{(w>>16)&31}"
 elif (w&0xff800000)==0x91000000: s=f"add x{w&31},x{(w>>5)&31},#{(w>>10)&0xfff}{'<<12' if w>>22&1 else ''}"
 elif (w&0xff800000)==0xf1000000: s=f"cmp x{(w>>5)&31},#{(w>>10)&0xfff}"
 elif (w&0xff800000)==0x71000000: s=f"cmp w{(w>>5)&31},#{(w>>10)&0xfff}"
 elif (w&0xff200000)==0xeb000000: s=f"cmp x{(w>>5)&31},x{(w>>16)&31}"
 elif (w&0xff200000)==0x6b000000: s=f"cmp w{(w>>5)&31},w{(w>>16)&31}"
 if s: print(f"{va:#x} {w:08x} {s}")
