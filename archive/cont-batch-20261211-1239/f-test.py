#!/usr/bin/env python3
"""F: IMAGE-containment patch (isolated copy) vs c- positives/negatives. Offline."""
import json,re,subprocess,sys,hashlib
from pathlib import Path
O=Path(__file__).parent; Y=O.parent
NEW=O/"f-probe-parser-v21-image-xcheck.py"; ORIG=Y/"adt-probe-batch2-20261211/probe_parser_v21.py"
PAGE="-- page: press any key (auto in 10s) --"
res=[]
def ck(c,n,x=""):
    res.append(bool(c)); print(("ok   " if c else "FAIL ")+n+(f"  {x}" if x else ""))
def fnv(ls):
    h=0x811c9dc5
    for l in ls:
        for b in (l+"\n").encode(): h=((h^b)*0x01000193)&0xffffffff
    return h
def recheck(lines):
    body=[l for l in lines if not l.startswith("[probe-v2/check]") and l!="[probe-v2/end]"]
    c=[l for l in body if l!=PAGE]
    return body+[f"[probe-v2/check] lines_before={len(c)} fnv1a32=0x{fnv(c):x}","[probe-v2/end]"]
def run(parser,path,tag):
    j=O/f"f-{tag}.json"
    r=subprocess.run([sys.executable,str(parser),str(path),"--json",str(j),
        "--collection-environment","offline F test, not device"],capture_output=True,text=True)
    return r,(json.loads(j.read_text()) if j.exists() else {})

ck(hashlib.sha256(ORIG.read_bytes()).hexdigest()=="ad258302e7c08a9ab0284424fb61209f5539bbfd1ef21dc489a4766dca7046f6",
   "P0 original parser untouched (sha256 ad258302...7046f6)")

# positives from c-
for tag,src in [("qemu",O/"c-qemu-serial.log"),("host",O/"c-host-fdt.txt"),
                ("v2regress",Y/"probe-v2-20261211/qemu-probe-section.txt")]:
    r,d=run(NEW,src,tag)
    ck(r.returncode==0 and d.get("valid") is True,f"P c-{tag} still valid",f"rc={r.returncode} errors={d.get('errors')}")

# all c negatives still refused
negs=sorted(O.glob("c-neg-*.txt"))
for p in negs:
    r,d=run(NEW,p,"neg-"+p.stem[6:])
    ck(r.returncode!=0 and d.get("valid") is False,f"N {p.name} still refused",f"rc={r.returncode}")
print(f"     c-neg count={len(negs)}")

# the gap this patch closes: forged base, FNV recomputed
r0,d0=run(ORIG,O/"c-lim-image-base-refnv.txt","orig-lim-image")
ck(r0.returncode==0 and d0.get("valid") is True,"B baseline: ORIGINAL accepts forged IMAGE base 0x10000000")
r,d=run(NEW,O/"c-lim-image-base-refnv.txt","lim-image-now-refused")
errs="; ".join(d.get("errors",[]))
ck(r.returncode!=0 and d.get("valid") is False and "not contained" in errs,
   "N forged IMAGE base NOW refused by containment",f"rc={r.returncode} {errs}")

q=(O/"c-qemu-section.txt").read_text().splitlines()
def synth(name,old,new):
    lines=recheck([l.replace(old,new) for l in q])
    p=O/f"f-{name}.txt"; p.write_text("\n".join(lines)+"\n"); return p
IMG="IMAGE base=0x7c73a000 size=155648 code_type=1 data_type=2"
# containment, not equality: strictly inside the type1 entry [0x7c73a000,+155648)
p=synth("inside-not-equal",IMG,"IMAGE base=0x7c73b000 size=100000 code_type=1 data_type=2")
r,d=run(NEW,p,"inside-not-equal")
ck(r.returncode==0 and d.get("valid") is True,"P strict-interior IMAGE passes (containment, not equality)")
# 1 byte past entry end
p=synth("overflow-1b",IMG,"IMAGE base=0x7c73a000 size=155649 code_type=1 data_type=2")
r,d=run(NEW,p,"overflow-1b")
ck(r.returncode!=0 and "not contained" in "; ".join(d.get("errors",[])),"N size 1B past entry end refused")
# right range, wrong stated type
p=synth("wrong-type",IMG,"IMAGE base=0x7c73a000 size=155648 code_type=2 data_type=2")
r,d=run(NEW,p,"wrong-type")
ck(r.returncode!=0 and "not contained" in "; ".join(d.get("errors",[])),"N same range under code_type=2 refused")

# explicit residual limitations (accepted; documented gaps, NOT passes)
r,d=run(NEW,O/"c-lim-firmware-rev-refnv.txt","lim-firmware-rev")
ck(r.returncode==0 and d.get("valid") is True,
   "L firmware_rev forgery STILL accepted: no redundant source in log, unfixable in parser")
conv=re.search(r"^M type=7 start=0x([0-9a-f]+) pages=(\d+)", "\n".join(q), re.M)
cs=int(conv[1],16)
p=synth("lim-base-plus-type",IMG,f"IMAGE base=0x{cs:x} size=155648 code_type=7 data_type=2")
r,d=run(NEW,p,"lim-base-plus-type")
ck(r.returncode==0 and d.get("valid") is True,
   "L base+code_type forged together into a type7 entry STILL accepted (code_type has no redundant source)",
   f"conv_start=0x{cs:x} pages={conv[2]}")

print(f"\nTOTAL {sum(res)}/{len(res)} as expected (L = documented gaps, not parser passes)")
sys.exit(0 if all(res) else 1)
