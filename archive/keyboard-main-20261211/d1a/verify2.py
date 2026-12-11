import sys,struct,json,collections
sys.path.insert(0,'[REDACTED_PATH]')
from macho import M
data=open('[REDACTED_PATH]','rb').read()
top=M(data); segs=top.segments()
def va2off(va):
    for s in segs:
        if s['vmaddr']<=va<s['vmaddr']+s['filesize']:
            return s['fileoff']+(va-s['vmaddr']),s['name']
    return None,None
d=json.load(open("[REDACTED_PATH]"))
slide=int(d['collection_slide'],16); vt=int(d['vtable'],16)+slide
off,seg=va2off(vt); print('vtable seg',seg,'off found',off is not None)
# header two qwords before
pre=struct.unpack_from('<QQ',data,off-16); print('pre qwords zero?', [x==0 for x in pre], 'pre1 topbits',hex(pre[1]>>48))
raw=list(struct.unpack_from('<483Q',data,off))
exp=[int(a,16)+slide for a,b in d['slots']]; div=[int(b,16) for a,b in d['slots']]
print('raw==exp',sum(r==e for r,e in zip(raw,exp)))
print('raw zero',sum(r==0 for r in raw))
for bits in [16,24,32,36,40,43,44,45,46,47,48,51]:
    mask=(1<<bits)-1
    print('low',bits,'match exp low',sum((r&mask)==(e&mask) for r,e in zip(raw,exp)))
# bitfield stats: top 16, etc
print('raw>>63',collections.Counter(r>>63 for r in raw))
print('raw>>60',collections.Counter(r>>60 for r in raw).most_common(10))
print('(raw>>51)&0x1fff unique',len(set((r>>51)&0x1fff for r in raw)))
print('(raw>>48)&0xffff unique',len(set((r>>48)&0xffff for r in raw)))
# where does diversity appear? test all shifts 0..48 for 16-bit field == div
for sh in range(0,49):
    n=sum(((r>>sh)&0xffff)==dv for r,dv in zip(raw,div))
    if n>5: print('diversity field shift',sh,'matches',n)
# target offset relative to something: low bits vs exp - base candidates (segment vmaddrs, image base min)
bases={'minseg':min(s['vmaddr'] for s in segs if s['vmaddr'])}
for s in segs: bases[s['name']]=s['vmaddr']
for name,base in bases.items():
    for bits in [32,36,40,43,44,45,46,47,48,51,52]:
        mask=(1<<bits)-1
        n=sum((r&mask)==((e-base)&mask) for r,e in zip(raw,exp))
        if n>20: print('target-base',name,'bits',bits,'matches',n)
# chained fixups command
for cmd,sz,p in top.cmds:
    if cmd==0x80000034:
        doff,dsize=struct.unpack_from('<II',data,p+8); print('chained fixups datasize',dsize)
        hdr=struct.unpack_from('<IIIIIII',data,doff); print('fixups hdr version,starts,imports,symbols,imports_count,imports_fmt,symbols_fmt',hdr)
        starts=doff+hdr[1]; segcount,=struct.unpack_from('<I',data,starts); print('seg_count',segcount)
        offs=struct.unpack_from(f'<{segcount}I',data,starts+4); print('seg info offsets nonzero',[(i,segs[i]['name'] if i<len(segs) else '?') for i,o in enumerate(offs) if o])
        for i,o in enumerate(offs):
            if not o: continue
            q=starts+o; size,page_size,ptr_fmt=struct.unpack_from('<IHH',data,q); seg_off,=struct.unpack_from('<Q',data,q+8); maxv,=struct.unpack_from('<I',data,q+16); pc,=struct.unpack_from('<H',data,q+20)
            print(' seg',i,segs[i]['name'],'page_size',page_size,'pointer_format',ptr_fmt,'max_valid_ptr nonzero',bool(maxv),'page_count',pc)
