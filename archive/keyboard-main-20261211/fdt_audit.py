#!/usr/bin/env python3
"""Read-only FDT dumper written for the yudi keyboard audit (2026-12-11).
Parses vendor_boot v4 base DTBs and a DTBO overlay; prints selected nodes.
No execution of anything found in the images; pure struct parsing."""
import struct, sys, hashlib

def u32(b,o): return struct.unpack_from(">I",b,o)[0]

class Node:
    def __init__(self,name,path):
        self.name=name; self.path=path; self.props={}; self.kids=[]

def parse_fdt(b, off=0):
    assert u32(b,off)==0xd00dfeed, hex(u32(b,off))
    total=u32(b,off+4); s_off=u32(b,off+8); st_off=u32(b,off+12)
    s_size=u32(b,off+36) if len(b)>=off+40 else 0
    def cstr(o):
        e=b.index(b"\0",o); return b[o:e].decode("utf-8","replace")
    p=off+s_off; stack=[]; root=None
    while True:
        tok=u32(b,p); p+=4
        if tok==1:
            name=cstr(p); p+=len(name)+1; p=(p+3)&~3
            path=(stack[-1].path.rstrip("/")+"/"+name) if stack else "/"
            if not stack: path="/"
            n=Node(name,path)
            if stack: stack[-1].kids.append(n)
            else: root=n
            stack.append(n)
        elif tok==2: stack.pop()
        elif tok==3:
            ln=u32(b,p); no=u32(b,p+4); p+=8
            name=cstr(off+st_off+no); val=b[p:p+ln]; p+=ln; p=(p+3)&~3
            stack[-1].props[name]=val
        elif tok==4: pass
        elif tok==9: break
        else: raise ValueError(f"bad token {tok} @{p}")
    return root,total

def walk(n):
    yield n
    for k in n.kids: yield from walk(k)

def fmt(v):
    if len(v)==0: return "(empty)"
    if v.endswith(b"\0") and all(32<=c<127 or c==0 for c in v):
        parts=[x.decode() for x in v.rstrip(b"\0").split(b"\0")]
        if all(parts): return ",".join(repr(x) for x in parts)
    if len(v)%4==0:
        return "<"+" ".join(hex(x) for x in struct.unpack(f">{len(v)//4}I",v))+">"
    return v.hex()

def show(n,depth=0,maxd=2):
    print("  "*depth+n.path)
    for k,v in n.props.items(): print("  "*depth+f"  {k} = {fmt(v)}")
    if depth<maxd:
        for k in n.kids: show(k,depth+1,maxd)

def symbols(root):
    for n in walk(root):
        if n.name=="__symbols__":
            return {k:v.rstrip(b"\0").decode() for k,v in n.props.items()}
    return {}

def bypath(root):
    return {n.path:n for n in walk(root)}

def vendor_dtbs(path):
    b=open(path,"rb").read()
    assert b[:8]==b"VNDRBOOT"
    page=struct.unpack_from("<I",b,12)[0]
    ram=struct.unpack_from("<I",b,24)[0]
    hdr=struct.unpack_from("<I",b,2096)[0] if False else None
    # vendor_boot v4: header_size at 2120? Use known computed layout scan:
    # find dtb_size/dtb_addr fields per spec offsets 2112/2120 (u32,u64) fallback scan
    # Simpler robust: scan for FDT magic after ramdisk region and chain totalsize.
    out=[]; i=0
    while True:
        i=b.find(struct.pack(">I",0xd00dfeed),i)
        if i<0: break
        try:
            total=u32(b,i+4)
            if 100000<total<2000000 and u32(b,i+20) in (16,17):
                out.append((i,total,hashlib.sha256(b[i:i+total]).hexdigest()))
                i+=total; continue
        except Exception: pass
        i+=4
    return b,out

if __name__=="__main__":
    vb=sys.argv[1]; b,dtbs=vendor_dtbs(vb)
    print("vendor_boot DTBs:",len(dtbs))
    for idx,(off,total,h) in enumerate(dtbs[:3]):
        root,_=parse_fdt(b,off); sym=symbols(root); paths=bypath(root)
        print(f"\n=== base[{idx}] off={off} size={total} sha256={h}")
        print("model",fmt(root.props.get("model",b"")),"compatible",fmt(root.props.get("compatible",b"")),
              "msm-id",fmt(root.props.get("qcom,msm-id",b"")))
        for s in sorted(sym):
            if any(t in s.lower() for t in ("se13","tlmm","clock_gcc","gcc","l12c","l13c","qupv3")):
                print(f"symbol {s} = {sym[s]}")
        for s in ("qupv3_se13_i2c","qupv3_se13","tlmm","clock_gcc"):
            if s in sym and sym[s] in paths:
                print(f"\n-- {s}"); show(paths[sym[s]],0,1 if s!="tlmm" else 0)
        for s in ("L12C","L13C","qupv3_se13_i2c_pins"):
            if s in sym and sym[s] in paths:
                print(f"\n-- {s}"); show(paths[sym[s]],0,3)
                par=sym[s].rsplit("/",1)[0]
                if par in paths and s!="qupv3_se13_i2c_pins":
                    print(f"-- parent of {s}"); show(paths[par],0,0)
        # wrapper-core phandle target of SE13
        se=paths[sym["qupv3_se13_i2c"]]
        ph=struct.unpack(">I",se.props["qcom,wrapper-core"])[0]
        for n in walk(root):
            if n.props.get("phandle") and struct.unpack(">I",n.props["phandle"])[0]==ph:
                print("\n-- wrapper-core"); show(n,0,1)
    if len(sys.argv)>2:
        ob=open(sys.argv[2],"rb").read(); oroot,ot=parse_fdt(ob,0)
        print(f"\n=== overlay size={ot} sha256={hashlib.sha256(ob).hexdigest()}")
        for n in walk(oroot):
            blob=(n.path+" "+" ".join(n.props)).lower()
            vals=b" ".join(n.props.values()).lower()
            if "nanosic" in blob or b"nanosic" in vals or n.name in ("fragment@39","fragment@35","fragment@29","fragment@37","fragment@38","fragment@105","fragment@17","fragment@40"):
                print("\n-- overlay node"); show(n,0,4)
        for n in walk(oroot):
            if n.name in ("__fixups__","__local_fixups__"):
                for k,v in n.props.items():
                    if any(t in k for t in ("se13","tlmm","L12C","L13C")):
                        print("fixup",k,fmt(v))
