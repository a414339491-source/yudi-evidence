#!/usr/bin/env python3
# Minimal AArch64 BL/ADRP+ADD xref extractor (read-only)
import sys,struct,bisect
sys.path.insert(0,'[REDACTED_PATH]')
from k2_syms import entries,symbols,d
from k2_parse import segments
# va->fileoff from all segments (prefer kernel)
segs=[]
for name,vm,fo in entries:
 for s in segments(fo):
  if s['filesize'] and s['vmaddr']: segs.append((s['vmaddr'],s['vmaddr']+s['filesize'],s['fileoff'],name,s['name']))
def va2off(va):
 hits=[x for x in segs if x[0]<=va<x[1]]
 return hits[0][2]+(va-hits[0][0]) if hits else None
allsyms=[]
for name,vm,fo in entries:
 ft,syms,cs=symbols(fo)
 for s,t,v in syms:
  if v and t&0x0e==0x0e: allsyms.append((v,s,name))
allsyms=sorted(set(allsyms)); addrs=[a for a,_,_ in allsyms]
def symat(va):
 i=bisect.bisect_right(addrs,va)-1
 if i<0: return '?'
 a,s,n=allsyms[i]; return f"{s}+{va-a:#x}" if va-a<0x20000 else '?'
def cstr_va(va):
 o=va2off(va)
 if o is None: return None
 e=d.find(b'\0',o); b=d[o:min(e,o+160)]
 return b.decode() if b and all(32<=c<127 for c in b) else None
def sx(x,n): return x-(1<<n) if x>>(n-1) else x
def analyze(name):
 cands=[(a,n) for a,s,n in allsyms if s==name]
 print(name,cands)
 for start,_ in cands:
  i=bisect.bisect_right(addrs,start)
  end=addrs[i] if i<len(addrs) else start+0x1000
  # cap: next distinct addr may be far if aliases; limit 0x3000
  print(f'  {start:#x}..{end:#x} size={end-start}')
  regs={}
  for va in range(start,min(end,start+0x4000),4):
   o=va2off(va); w,=struct.unpack_from('<I',d,o)
   if (w&0x9f000000)==0x90000000: # adrp
    imm=sx(((w>>3)&0x1ffffc)|((w>>29)&3),21)<<12; regs[w&31]=(va&~0xfff)+imm
   elif (w&0xff800000)==0x91000000: # add imm64
    rd,rn,imm=w&31,(w>>5)&31,(w>>10)&0xfff
    if (w>>22)&1: imm<<=12
    if rn in regs:
     v=regs[rn]+imm; regs[rd]=v; s=cstr_va(v)
     print(f'   {va:#x} add x{rd}={v:#x} {symat(v)}'+(f' {s!r}' if s else ''))
   elif (w&0xfc000000)==0x94000000: # bl
    t=va+(sx(w&0x3ffffff,26)<<2); print(f'   {va:#x} BL {t:#x} {symat(t)}')
   elif (w&0xfc000000)==0x14000000:
    t=va+(sx(w&0x3ffffff,26)<<2); print(f'   {va:#x} B {t:#x} {symat(t)}')
if __name__=='__main__':
 for n in sys.argv[1:]: analyze(n)
