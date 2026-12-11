#!/usr/bin/env python3
# QEMU-only EXPERIMENT ADT structural rewrite. Identity values are never printed.
import struct, sys, hashlib, copy, os, json
SRC=os.path.expanduser('archive/kernel-today-20261211/a-media/extract/kernel.macho.adt')
class Node:
    __slots__=('props','children')
    def __init__(s,p,c): s.props=p; s.children=c  # props: [rawname32, data, pad]
def parse(b,off=0):
    np,nc=struct.unpack_from('<II',b,off); off+=8; props=[]
    for _ in range(np):
        raw=b[off:off+32]; ln,=struct.unpack_from('<I',b,off+32); off+=36
        data=b[off:off+ln]; padlen=(-ln)%4; pad=b[off+ln:off+ln+padlen]; off+=ln+padlen
        props.append([raw,data,pad])
    ch=[]
    for _ in range(nc):
        n,off=parse(b,off); ch.append(n)
    return Node(props,ch),off
def ser(n):
    out=struct.pack('<II',len(n.props),len(n.children))
    for raw,data,pad in n.props:
        out+=raw+struct.pack('<I',len(data))+data
        p=(-len(data))%4; out+=(pad+b'\0'*4)[:p]
    for c in n.children: out+=ser(c)
    return out
def pname(p): return p[0].split(b'\0')[0].decode()
def get(n,k):
    for p in n.props:
        if pname(p)==k: return p
def name(n):
    p=get(n,'name'); return p[1].split(b'\0')[0].decode() if p else '?'
def child(n,k):
    for c in n.children:
        if name(c)==k: return c
    raise KeyError(k)
def setp(n,k,data):
    p=get(n,k); assert p is not None,k; p[1]=data; p[2]=b'\0'*((-len(data))%4)
def describe(root):
    cpus=child(root,'cpus'); io=child(root,'arm-io'); intc=child(io,'intc')
    d={'root_children':[name(c) for c in root.children],
       'cpus':[name(c) for c in cpus.children],
       'arm_io_ranges':list(struct.unpack('<QQQ',get(io,'ranges')[1])),
       'intc_reg':list(struct.unpack('<QQQQ',get(intc,'reg')[1])),
       'intc_stride':struct.unpack('<Q',get(intc,'redistributor-stride')[1])[0] if get(intc,'redistributor-stride') else None,
       'intc_compatible':get(intc,'compatible')[1].decode(errors='replace'),
       'intc_props':[pname(p) for p in intc.props]}
    psci=[c for c in root.children if name(c)=='psci']
    d['psci_props']=[pname(p) for p in psci[0].props] if psci else None
    if psci and get(psci[0],'method'): d['psci_method']=get(psci[0],'method')[1].decode(errors='replace')
    if cpus.children:
        c0=cpus.children[0]
        d['cpu0_props']={pname(p):(list(p[1]) if len(p[1])<=16 else len(p[1])) for p in c0.props}
    return d
def diff(a,b,path='',out=None):
    # redacted structural diff: only paths/property names/lengths, never values outside known geometry
    out=[] if out is None else out
    pa={pname(p):p[1] for p in a.props}; pb={pname(p):p[1] for p in b.props}
    for k in sorted(set(pa)|set(pb)):
        if pa.get(k)!=pb.get(k): out.append(f"{path or '/'} prop {k}: {len(pa.get(k,b''))}B -> {len(pb.get(k,b''))}B")
    ca={name(c):c for c in a.children}; cb={name(c):c for c in b.children}
    for k in sorted(set(ca)|set(cb)):
        if k not in cb: out.append(f"{path}/{k} removed")
        elif k not in ca: out.append(f"{path}/{k} added")
        else: diff(ca[k],cb[k],f"{path}/{k}",out)
    return out
def main():
    variant=sys.argv[1] if len(sys.argv)>1 else 'q1'
    outpath=sys.argv[2]
    raw=open(SRC,'rb').read(); root,end=parse(raw)
    assert end==len(raw), (end,len(raw))
    rt=ser(root); assert rt==raw, 'roundtrip mismatch'
    print(f"roundtrip OK bytes={len(raw)} sha256={hashlib.sha256(raw).hexdigest()} end={end}")
    orig,_=parse(raw)
    if variant=='roundtrip':
        open(outpath,'wb').write(rt); print('wrote roundtrip'); return
    cpus=child(root,'cpus')
    assert [name(c) for c in cpus.children]==[f'cpu{i}' for i in range(8)]
    cpu0_before=ser(cpus.children[0])
    cpus.children=cpus.children[:1]
    io=child(root,'arm-io'); intc=child(io,'intc')
    setp(io,'ranges',struct.pack('<QQQ',0,0x08000000,0x01000000))
    setp(intc,'reg',struct.pack('<QQQQ',0,0x10000,0x0A0000,0xF60000))
    setp(intc,'redistributor-stride',struct.pack('<Q',0x20000))
    if variant=='q1':
        assert ser(cpus.children[0])==cpu0_before
    elif variant=='q2-core0':
        setp(cpus.children[0],'name',b'core0\0')
    elif variant=='q1-clusterP':
        setp(cpus.children[0],'cluster-type',struct.pack('<I',0x50))
    elif variant=='q1-nocluster':
        cpus.children[0].props=[p for p in cpus.children[0].props if pname(p)!='cluster-type']
    elif variant=='q1-hvc':
        setp(child(root,'psci'),'method',b'hvc\0')
    elif variant=='q1-ctrr1':
        ch=child(root,'chosen'); assert get(ch,'kernel-ctrr-to-be-enabled') is None
        nm=b'kernel-ctrr-to-be-enabled'; ch.props.append([nm+b'\0'*(32-len(nm)),struct.pack('<I',1),b''])
    elif variant=='q1-nopsci':
        root.children=[c for c in root.children if name(c)!='psci']
    else: raise SystemExit(f'unknown variant {variant}')
    data=ser(root); open(outpath,'wb').write(data)
    back,end2=parse(data); assert end2==len(data) and ser(back)==data
    print(f"EXPERIMENT variant={variant} bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
    print(json.dumps(describe(back),indent=1,ensure_ascii=False))
    print('redacted structural diff vs original:')
    for x in diff(orig,back): print(' ',x)
if __name__=='__main__': main()
