#!/usr/bin/env python3
"""Read-only FDT extraction of UFS-relevant nodes from stock vendor_boot
base DTBs (idx0/1/2 Cape candidates) + DTBO entry 40 overlay check.
Prints decoded fields only; no DTB bytes are emitted or written."""
import struct, sys, hashlib, json

def u32be(b,o): return struct.unpack_from(">I",b,o)[0]

def parse_fdt(b, base=0):
    magic,total,off_struct,off_str,off_rsv,ver,lastcomp,bootcpu,sz_str,sz_struct = struct.unpack_from(">10I",b,base)
    assert magic==0xd00dfeed, hex(magic)
    strings=b[base+off_str:base+off_str+sz_str]
    def s(o):
        e=strings.index(b"\0",o); return strings[o:e].decode()
    pos=base+off_struct; end=pos+sz_struct
    root=None; stack=[]
    while pos<end:
        tok=u32be(b,pos); pos+=4
        if tok==1: # begin node
            e=b.index(b"\0",pos); name=b[pos:e].decode()
            pos=base+(((e-base)+4)&~3)
            node={"name":name,"props":{},"children":[]}
            if stack: stack[-1]["children"].append(node)
            else: root=node
            stack.append(node)
        elif tok==2: stack.pop()
        elif tok==3: # prop
            ln,noff=struct.unpack_from(">2I",b,pos); pos+=8
            stack[-1]["props"][s(noff)]=b[pos:pos+ln]
            pos=base+(((pos-base)+ln+3)&~3)
        elif tok==4: pass
        elif tok==9: break
        else: raise ValueError(f"bad token {tok}")
    return root,total

def walk(n,path=""):
    p=path+"/"+n["name"] if n["name"] else ""
    yield p or "/",n
    for c in n["children"]: yield from walk(c,p)

def cells(v): return list(struct.unpack(f">{len(v)//4}I",v)) if v and len(v)%4==0 else []
def text(v): return v.rstrip(b"\0").decode(errors="replace").split("\0") if v else []

vb=open("[REDACTED_PATH]","rb").read()
assert vb[:8]==b"VNDRBOOT"
# vendor_boot v4 header: dtb_size at 2100? scan documented fields
hdr=struct.unpack_from("<2I",vb,8)  # header_version, page_size
# v4: dtb_size offset 2100, dtb_addr 2104 (AOSP vendor_boot_img_hdr_v4)
dtb_size,dtb_addr=struct.unpack_from("<2I",vb,2100)
page=hdr[1]
# dtb follows header+ramdisks; instead locate FDT magics robustly
magics=[]
i=0
while True:
    i=vb.find(b"\xd0\x0d\xfe\xed",i)
    if i<0: break
    magics.append(i); i+=4
print(f"vendor_boot version={hdr[0]} page={page} dtb_size={dtb_size} fdt_magics={len(magics)}")
# sequential DTBs: start at first magic that parses and chain by totalsize
dtbs=[]
for m in magics:
    try:
        r,t=parse_fdt(vb,m)
    except Exception:
        continue
    if dtbs and m < dtbs[-1][0]+dtbs[-1][1]: continue
    dtbs.append((m,t,r))
print("parsed base DTBs:",len(dtbs))
for idx,(m,t,r) in enumerate(dtbs):
    print(idx,hex(m),t,text(r["props"].get("model")),text(r["props"].get("compatible")),
          [hex(x) for x in cells(r["props"].get("qcom,msm-id",b""))])

KEYS=("ufshc","ufs-phy","ufs_phy","clock-controller@100000","iommu@15000000",
      "apps_smmu","smmu","clkref")
def relevant(root):
    out={}
    for p,n in walk(root):
        comp=" ".join(text(n["props"].get("compatible",b"")))
        if any(k in p for k in ("ufshc@","ufs-phy","clock-controller@100000")) or \
           "ufs" in comp or ("smmu" in comp and "15000000" in p) or p.endswith("iommu@15000000"):
            out[p]=n
    return out

def show(label,root):
    print(f"\n=== {label} ===")
    rel=relevant(root)
    # phandle map for resolving iommus/clocks/resets targets
    ph={}
    for p,n in walk(root):
        for k in ("phandle","linux,phandle"):
            if k in n["props"]: ph[cells(n["props"][k])[0]]=p
    for p,n in sorted(rel.items()):
        print(p)
        for k in sorted(n["props"]):
            v=n["props"][k]
            if k in ("compatible","reg-names","clock-names","reset-names","interrupt-names","status","power-domain-names","dma-names"):
                print(f"  {k} = {text(v)}")
            elif k in ("reg","interrupts","iommus","clocks","resets","#address-cells","#size-cells","phandle",
                       "qcom,smmu-impl","#iommu-cells","qcom,ufs-bus-bw,num-cases") or "context" in k or "stream" in k or "bank" in k:
                cs=cells(v)
                extra=""
                if k in ("iommus","clocks","resets") and cs:
                    extra="  targets="+str([ph.get(c) for c in cs if c in ph])
                print(f"  {k} = {[hex(c) for c in cs]}{extra}")
            elif k.startswith("qcom,ufs-bus") or k in ("operating-points-v2","interconnects","interconnect-names"):
                print(f"  {k} = <{len(v)}B omitted>")
            else:
                cs=cells(v)
                print(f"  {k} = {[hex(c) for c in cs] if len(v)%4==0 and len(v)<=32 else f'<{len(v)}B>'}")
    return rel

rels={}
for idx in (0,1,2):
    rels[idx]=show(f"base idx{idx}",dtbs[idx][2]) if idx==2 else relevant(dtbs[idx][2])

# invariance: compare relevant node props idx0/1 vs idx2 (phandle values may differ? report)
print("\n=== invariance idx0/1 vs idx2 (relevant nodes) ===")
for idx in (0,1):
    a,b=rels[idx],rels[2]
    print(idx,"paths equal:",sorted(a)==sorted(b))
    diffs=[]
    for p in sorted(set(a)&set(b)):
        for k in sorted(set(a[p]['props'])|set(b[p]['props'])):
            if a[p]['props'].get(k)!=b[p]['props'].get(k): diffs.append((p,k))
    print(idx,"prop diffs:",diffs)

# DTBO entry40: any fragment touching ufs/smmu/gcc?
board=open("[REDACTED_PATH]","rb").read()
r,t=parse_fdt(board)
print(f"\n=== DTBO entry40 ({len(board)}B) ufs/smmu/clock mentions ===")
hits=0
for p,n in walk(r):
    comp=" ".join(text(n["props"].get("compatible",b"")))
    if "ufs" in p.lower() or "ufs" in comp or "smmu" in comp:
        print(p,comp,sorted(n["props"])); hits+=1
print("hits:",hits)
# symbols/fixups referencing ufshc
for p,n in walk(r):
    if p in ("/__fixups__","/__symbols__","/__local_fixups__"):
        ks=[k for k in n["props"] if "ufs" in k.lower() or "smmu" in k.lower() or "gcc" in k.lower()]
        print(p,"ufs/smmu/gcc keys:",ks)
