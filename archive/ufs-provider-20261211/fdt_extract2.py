#!/usr/bin/env python3
"""Read-only: base PHY/GDSC/GIC nodes + DTBO entry40 fragments that fix up
ufsphy_mem/ufshc_mem/gcc_ufs_phy_gdsc. Decoded fields only."""
import sys
sys.path.insert(0,"[REDACTED_PATH]")
# reuse parser by exec of definitions up to vendor_boot load
src=open("[REDACTED_PATH]").read()
exec(src.split("vb=open")[0])

vb=open("[REDACTED_PATH]","rb").read()
root,t=parse_fdt(vb,0x15dcc1c)  # idx2 CapeP, offset proven in fdt_extract run
ph={}
for p,n in walk(root):
    if "phandle" in n["props"]: ph[cells(n["props"]["phandle"])[0]]=p

def dump(p,n,skip=()):
    print(p)
    for k in sorted(n["props"]):
        if k in skip: continue
        v=n["props"][k]
        if k in ("compatible","reg-names","clock-names","reset-names","status","power-domain-names","interrupt-names","supply-names") or k.endswith("-supply") and len(v)%4:
            print(f"  {k} = {text(v)}")
        elif len(v)%4==0 and len(v)<=64:
            cs=cells(v); print(f"  {k} = {[hex(c) for c in cs]}")
        else: print(f"  {k} = <{len(v)}B>")

print("=== base idx2 phy/gdsc/gic/soc cells ===")
for p,n in walk(root):
    if "ufsphy" in p or "ufs_phy" in p or "interrupt-controller" in p or p in ("/","/soc"):
        dump(p,n,skip=("ranges","dma-ranges","bootargs","#address-cells") if p=="/soc" else ())
        if p=="/soc":
            print("  #address-cells",cells(n["props"].get("#address-cells",b"")),"#size-cells",cells(n["props"].get("#size-cells",b"")),
                  "ranges bytes",len(n["props"].get("ranges",b"")),"interrupt-parent",[ph.get(c) for c in cells(n["props"].get("interrupt-parent",b""))])
        if p=="/":
            print("  interrupt-parent",[ph.get(c) for c in cells(n["props"].get("interrupt-parent",b""))])
# gdsc may be child of gcc
for p,n in walk(root):
    if "gdsc" in p.lower() and "ufs" in p.lower(): dump(p,n)
print("symbols ufs:", {k:text(v) for p,n in walk(root) if p=="/__symbols__" for k,v in n["props"].items() if "ufs" in k})

board=open("[REDACTED_PATH]","rb").read()
r,t=parse_fdt(board)
print("\n=== DTBO entry40 fixups (ufs) ===")
fix={}
for p,n in walk(r):
    if p=="/__fixups__":
        for k,v in n["props"].items():
            if "ufs" in k: fix[k]=text(v); print(k,text(v))
print("\n=== fragments named in those fixups ===")
wanted=set()
for v in fix.values():
    for s in v: wanted.add(s.split(":")[0])
for p,n in walk(r):
    if p in wanted or any(p.startswith(w+"/") for w in wanted):
        dump(p,n)

print("\n=== gdsc node, phy clocks, soc ranges ===")
for p,n in walk(root):
    if p=="/soc/qcom,gdsc@187004": dump(p,n)
    if p=="/soc/ufsphy_mem@1d80000": print("phy clocks cells",[hex(c) for c in cells(n["props"]["clocks"])])
    if p=="/soc": print("soc ranges",[hex(c) for c in cells(n["props"]["ranges"])])
    if p=="/soc/ufshc@1d84000": print("ufshc freq-table-hz",cells(n["props"]["freq-table-hz"]))
