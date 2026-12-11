#!/usr/bin/env python3
# Self-written read-only FDT reader. Reads stock vendor_boot Cape base DTB
# (index by model) + yudi-board.dtb (dtbo entry), dumps USB-related nodes.
import struct, hashlib, re, sys
sys.path.insert(0, "[REDACTED_PATH]")
from fdt import parse, cells, show, phmap, isstr

vb = open("[REDACTED_PATH]","rb").read()
print("vendor_boot", len(vb), hashlib.sha256(vb).hexdigest())
bases=[]
i=0
while True:
    i = vb.find(bytes.fromhex("d00dfeed"), i)
    if i<0: break
    total, = struct.unpack(">I", vb[i+4:i+8])
    if 100000 < total < 2000000 and i+total <= len(vb):
        try:
            n = parse(vb[i:i+total])
            model = n.get("",{}).get("model",b"").rstrip(b"\0").decode("utf-8","replace")
            bases.append((i,total,model,n))
        except Exception: pass
    i += 4
for off,total,model,n in bases: print("base", off, total, model, hashlib.sha256(vb[off:off+total]).hexdigest())
# Cape (not LTE, not CapeP) as primary; verify USB nodes equal across 3 Cape
cape=[b for b in bases if "Cape" in b[2]]
primary=[b for b in cape if b[2].endswith("Cape SoC")][0]
nodes=primary[3]; ph=phmap(nodes)
print("\nPRIMARY", primary[2], primary[0], primary[1])

KEYS=re.compile(r"(ssusb|dwc3|hsphy|ssphy|gdsc@149004|apps-smmu@15000000$|ucsi|pmic-glink|charger|vbus|otg|eusb|repeater|fsa4480|i2c@994000|usb)", re.I)
hits=[p for p in nodes if KEYS.search(p) and "__symbols__" not in p and "pinctrl" not in p]
print("base usb-ish paths:", len(hits))
for p in hits: print(" ",p)
# dump core nodes fully
core=[p for p in hits if re.search(r"(ssusb|dwc3|hsphy|ssphy|gdsc@149004|ucsi|pmic-glink|i2c@994000$|charger)",p)]
for p in core: show(nodes,ph,p)
# regulators referenced by hsphy/ssphy
refs=set()
for p in core:
    for k,v in nodes[p].items():
        if "supply" in k or "regulator" in k:
            for c in cells(v):
                if c in ph: refs.add(ph[c])
print("\n--- supply target nodes (+parents) ---")
for p in sorted(refs):
    show(nodes,ph,p); show(nodes,ph,p.rsplit("/",1)[0])
# any prop mentioning vbus/otg anywhere (base)
print("\n--- base props matching vbus|otg|boost|role-switch|typec (path key) ---")
for p,pr in nodes.items():
    for k,v in pr.items():
        if re.search(r"vbus|otg|boost|role-switch",k,re.I) or (k=="compatible" and re.search(rb"vbus|otg|typec|ucsi|charger|smb|pmic-glink",v,re.I)):
            print(p,"|",k,"|", (v.rstrip(b'\0').decode('utf-8','replace') if isstr(v) else [hex(x) for x in cells(v)]))
# smmu node + tbu ranges
show(nodes,ph,"/soc/apps-smmu@15000000")
for p in sorted(nodes):
    if "tbu@" in p: show(nodes,ph,p)
# interconnect / bcm voters referenced? print ssusb interconnect targets already shown
# symbols of interest
sym=nodes.get("/__symbols__",{})
print("\n--- base symbols usb/repeater/ldo/charger ---")
for k,v in sorted(sym.items()):
    if re.search(r"usb|repeater|charger|ucsi|vbus",k,re.I): print(k,"=",v.rstrip(b'\0').decode())
# equality of usb core across Cape trees (drop phandle props)
def norm(n,p):
    return {k:v for k,v in n.get(p,{}).items() if k not in ("phandle","linux,phandle")}
print("\n--- Cape 3-tree equality (raw incl phandle cells may differ) ---")
for p in core[:12]:
    hs=[hashlib.sha256(repr(sorted(norm(b[3],p).items())).encode()).hexdigest()[:12] for b in cape]
    print(p, hs)

print("\n\n######## DTBO yudi-board.dtb ########")
d=open("[REDACTED_PATH]","rb").read()
print(len(d), hashlib.sha256(d).hexdigest())
n2=parse(d); ph2=phmap(n2)
for p in sorted(n2):
    pr=n2[p]
    comp=pr.get("compatible",b"")
    if KEYS.search(p) or re.search(rb"usb|repeater|fsa4480|charger|ucsi|vbus|ps5169|nxp",comp,re.I):
        if "__fixups__" in p or "__symbols__" in p: continue
        show(n2,ph2,p)
print("\n--- dtbo fixups usb/repeater/i2c/charger/ldo ---")
for p,pr in n2.items():
    if "fixup" in p:
        for k,v in pr.items():
            s=v.decode("utf-8","replace")
            if re.search(r"usb|repeater|charger|ucsi|fragment@(23|24|25|36|48|49)\b",k+s,re.I):
                print(p,k,"=",s.rstrip("\0").split("\0"))
print("\n--- dtbo props vbus/otg/boost ---")
for p,pr in n2.items():
    for k,v in pr.items():
        if re.search(r"vbus|otg|boost",k,re.I):
            print(p,"|",k,"|",(v.rstrip(b'\0').decode('utf-8','replace') if isstr(v) else [hex(x) for x in cells(v)]))
