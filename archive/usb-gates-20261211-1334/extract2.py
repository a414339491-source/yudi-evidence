#!/usr/bin/env python3
import struct,sys,re
sys.path.insert(0,"[REDACTED_PATH]")
from fdt import parse,cells,show,phmap,isstr
vb=open("[REDACTED_PATH]","rb").read()
n=parse(vb[22443540:22443540+480776]); ph=phmap(n)
sym={k:v.rstrip(b'\0').decode() for k,v in n.get("/__symbols__",{}).items()}
for k in ("S10B","L2B","L5B","L10C","L1B","qupv3_se5_i2c","clock_rpmh","apps_smmu","pm8350c_gpios"):
    print(k,"=",sym.get(k))
    if k in sym:
        show(n,ph,sym[k]); show(n,ph,sym[k].rsplit("/",1)[0])
for p in ("/soc/i2c@994000/fsa4480@42","/soc/qcom,pmic_glink","/soc/rsc@17a00000","/soc/rsc@17a00000/qcom,rpmhclk","/soc/qcom,msm-eud@88e0000","/soc/usb_nop_phy"):
    show(n,ph,p)
# all base iommus (SID census: is 0 unique? who else 0?)
print("\n--- base iommus census ---")
for p,pr in sorted(n.items()):
    if "iommus" in pr:
        c=cells(pr["iommus"]); print(p,[hex(x) for x in c],"->",ph.get(c[0]) if c else None)
# se5 pinctrl
for p in sorted(n):
    if "qupv3_se5_i2c" in p and "pinctrl" in p: show(n,ph,p)
print("\n\n#### DTBO fragments 21,23,24,25,26,41,48,49 full ####")
d=open("[REDACTED_PATH]","rb").read()
n2=parse(d); ph2=phmap(n2)
for f in (21,23,24,25,26,41,48,49):
    for p in sorted(n2):
        if re.match(rf"/fragment@{f}(/|$)",p): show(n2,ph2,p)
print("\n--- dtbo compatible census charger/smb/bq/sc/usb/typec/pd ---")
for p,pr in sorted(n2.items()):
    c=pr.get("compatible",b"")
    if re.search(rb"charger|smb|bq2|sc8|typec|usb|pd-|fsa|repeater|wusb|cp-|charge",c,re.I):
        print(p,c.rstrip(b'\0'))
print("\n--- base compatible census same ---")
for p,pr in sorted(n.items()):
    c=pr.get("compatible",b"")
    if re.search(rb"charger|smb|bq2|sc8|typec|fsa|repeater|wusb|cp-|charge",c,re.I):
        print(p,c.rstrip(b'\0'))
