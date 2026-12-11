#!/usr/bin/env python3
"""G end-to-end: host C unit output + fresh QEMU log through g parser CLI +
synthetic UFS/adaptation logs + refnv'd negatives. Independent FNV here."""
import hashlib, json, pathlib, re, subprocess, sys
O = pathlib.Path(__file__).parent
PAGE = "-- page: press any key (auto in 10s) --"
res = []
def case(name, ok, detail=""):
    res.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f"  {detail}" if detail and not ok else ""))

def fnv(lines):
    h = 2166136261
    for l in lines:
        for b in (l + "\n").encode(): h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h
def refnv(lines):
    lines = [l for l in lines if not l.startswith("[probe-v2/check]") and l != "[probe-v2/end]"]
    counted = [l for l in lines if l != PAGE]
    return lines + [f"[probe-v2/check] lines_before={len(counted)} fnv1a32=0x{fnv(counted):x}",
                    "[probe-v2/end]"]
def run_parser(name, lines):
    p = O / f"g-{name}.txt"; p.write_text("\n".join(lines) + "\n")
    j = O / f"g-{name}.json"
    r = subprocess.run([sys.executable, str(O/"g-probe-parser-v22.py"), str(p),
                        "--json", str(j)], capture_output=True, text=True)
    return r.returncode, json.loads(j.read_text())

# ---- host C unit output (shared probe source) ----
H = (O/"g-ug-host-output.txt").read_text().splitlines()
case("host rev1 media all na", H[0].endswith("lowest_aligned=na logical_per_physical=na optimal_granularity=na"))
case("host rev2 granularity na only", "lowest_aligned=111 logical_per_physical=7 optimal_granularity=na" in H[1])
case("host rev3 full + wc normalised", H[2].startswith("UG 2 media writecaching=1 ") and H[2].endswith("optimal_granularity=9"))
case("host UFS identity pun0 lun3", "UG 10 ufs pun=0 lun=3" in H)
case("host SCSI u16LE pun258 lun5 + HD skeleton", "UG 11 scsi pun=258 lun=5" in H and "UG 11 node 1 type=4 sub=1 len=42" in H)
case("host HD payload bytes never printed", not any(x in "\n".join(H) for x in ("222","0xde","dead","223 224")))
case("host absent explicit", "UG 12 path absent" in H)
case("host len<4 truncated, node excluded", "UG 13 path nodes=1 bytes=12 truncated=1" in H)
case("host 1024B cap truncated", "UG 14 path nodes=1 bytes=1024 truncated=1" in H)
case("host 32-node cap truncated", "UG 15 path nodes=32 bytes=128 truncated=1" in H)
case("host dual identity -> no identity line", not any(l.startswith(("UG 16 ufs","UG 16 scsi")) for l in H))
case("host near-miss shapes -> no identity", not any(l.startswith(("UG 17 ufs","UG 17 scsi")) for l in H))
case("host vendor+end-instance walked", "UG 18 path nodes=3 bytes=28 truncated=0" in H)

# ---- fresh QEMU ----
sec = (O/"g-qemu-section.txt").read_text().splitlines()
rc, d = run_parser("qemu-reparse", sec)
u = d["ufs_geometry"]
case("QEMU CLI valid rc0", rc == 0 and d["valid"] and not d["errors"], str(d["errors"]))
counted = [l for l in sec[:[i for i,l in enumerate(sec) if l.startswith("[probe-v2/check]")][0]] if l != PAGE]
case("QEMU independent FNV/lines", d["check"]["fnv1a32"] == fnv(counted) and d["check"]["lines_before"] == len(counted))
case("QEMU SCSI lun=2 as configured", "UG 0 scsi pun=0 lun=2" in sec and "UG 1 scsi pun=0 lun=2" in sec)
case("QEMU GPT logical HD node 4/1/42", "UG 1 node 3 type=4 sub=1 len=42" in sec)
case("QEMU fake GUIDs absent from log", "deadbeef" not in "\n".join(sec).lower() and "444455556666" not in "\n".join(sec))
case("QEMU proto: scsi diskinfo+blockio2, logical partinfo, ESP sfs",
     "UG 0 proto blockio2=1 diskio=1 partinfo=0 sfs=0 diskinfo=1" in sec and
     "UG 1 proto blockio2=1 diskio=1 partinfo=1 sfs=0 diskinfo=0" in sec and
     "UG 2 proto blockio2=0 diskio=1 partinfo=0 sfs=1 diskinfo=0" in sec)
case("QEMU capacities = synthetic disks", [h["bytes"] for h in d["blockio"]["handles"]] ==
     [128*1024*1024, (262110-2048+1)*512, 64*1024*1024, 256*1024*1024])
case("QEMU EDK2 lpp=0 -> missing not error", any("logical_per_physical=0" in m for m in u["missing"]) and u["valid"])
case("QEMU AAVMF has no UFS BlockIO (4 handles, no ufs line)",
     d["blockio"]["count"] == 4 and not any(" ufs pun=" in l for l in sec))
case("QEMU provider_ready false + hard gates", u["provider_ready"] is False and
     any("main-LUN" in m for m in u["missing"]) and any("max transfer" in m for m in u["missing"]))
W = pathlib.Path.home()/".cache/yudi-tmp/probe-v22-g-qemu"
before = {"data.img":"a6d72ac7690f53be6ae46ba88506bd97302a093f7108472bd9efc3cefda06484",
 "scsi.img":"4c6c176022d43f1c49c59800afd4bb971a60d38219ae30b0185dae0620adc769",
 "ufs0.img":"3b6a07d0d404fab4e23b6d34bc6696a6a312dd92821332385e5af7c01c421351",
 "ufs1.img":"83ee47245398adee79bd9c0a8bc57b821e92aba10f5f9ade8a5d1fae4d8c4302"}
case("QEMU synthetic disks unchanged (sha256)",
     all(hashlib.sha256((W/k).read_bytes()).hexdigest() == v for k,v in before.items()))

# ---- v2.1 regression ----
old = (O/"c-qemu-section.txt").read_text().splitlines()
rc, d = run_parser("v21-regress", old)
case("v2.1 log still valid, ufs_geometry missing", rc == 0 and d["valid"] and d["ufs_geometry"] == "missing")

# ---- synthetic UFS block spliced into QEMU frame ----
def splice(block):
    a = [i for i,l in enumerate(sec) if l.startswith("BLOCKIO ")][0]
    b = [i for i,l in enumerate(sec) if l.startswith("[map/start]")][0]
    return refnv(sec[:a] + block + sec[b:])
UFS = """BLOCKIO handles status=0x0 count=4 (geometry only, no content read)
B 0 id=1 rev=0x2001f present=1 removable=0 logical=0 readonly=0
B 0 block=4096 last=999 bytes=4096000 ioalign=4096
B 1 id=1 rev=0x10000 present=1 removable=0 logical=0 readonly=0
B 1 block=4096 last=99 bytes=409600 ioalign=0
B 2 id=1 rev=0x2001f present=0 removable=1 logical=0 readonly=0
B 2 block=0 last=0 bytes=0 ioalign=0
B 3 no-media
UFSGEO start handles=4 tier=A
UG 0 media writecaching=1 lowest_aligned=0 logical_per_physical=1 optimal_granularity=32
UG 0 path nodes=3 bytes=22 truncated=0
UG 0 node 0 type=2 sub=1 len=12
UG 0 node 1 type=3 sub=25 len=6
UG 0 node 2 type=127 sub=255 len=4
UG 0 ufs pun=0 lun=0
UG 0 proto blockio2=0 diskio=1 partinfo=0 sfs=0 diskinfo=0
UG 1 media writecaching=0 lowest_aligned=na logical_per_physical=na optimal_granularity=na
UG 1 path nodes=3 bytes=22 truncated=0
UG 1 node 0 type=2 sub=1 len=12
UG 1 node 1 type=3 sub=25 len=6
UG 1 node 2 type=127 sub=255 len=4
UG 1 ufs pun=0 lun=1
UG 1 proto blockio2=0 diskio=1 partinfo=0 sfs=0 diskinfo=0
UG 2 media writecaching=0 lowest_aligned=0 logical_per_physical=0 optimal_granularity=0
UG 2 path absent
UG 2 proto blockio2=0 diskio=0 partinfo=0 sfs=0 diskinfo=0
UG 3 path absent
UG 3 proto blockio2=0 diskio=0 partinfo=0 sfs=0 diskinfo=0
UFSGEO end identified=2 physical=2 logical=0""".splitlines()
rc, d = run_parser("synth-ufs", splice(UFS))
case("synthetic 2xUFS+old-rev+present0+no-media valid", rc == 0 and d["valid"], str(d["errors"]))
case("synthetic provider_ready still false, no main LUN field",
     d["ufs_geometry"]["provider_ready"] is False and "main" not in json.dumps(d["ufs_geometry"].get("handles")))

def neg(name, lines, needle):
    rc, d = run_parser(f"neg-{name}", lines)
    case(f"neg {name} refused", rc == 1 and not d["valid"] and any(needle in e for e in d["errors"]),
         str(d["errors"][:3]))
def mut(block, old, new=None):
    return [x for l in block for x in ([new] if l == old and new else [] if l == old else [l])]
neg("drop-ufsgeo-v22", splice([l for l in UFS if not l.startswith(("UG ","UFSGEO"))]), "UFSGEO")
neg("ufsgeo-under-v21-banner",
    refnv([l.replace("probe v2.2","probe v2.1") for l in splice(UFS)]), "pre-v2.2")
neg("duplicate-physical-lun", splice(mut(UFS,"UG 1 ufs pun=0 lun=1","UG 1 ufs pun=0 lun=0")), "duplicate physical")
neg("identity-without-node", splice(mut(UFS,"UG 0 node 1 type=3 sub=25 len=6","UG 0 node 1 type=3 sub=10 len=6")), "without exact")
neg("path-sum-lie", splice(mut(UFS,"UG 0 path nodes=3 bytes=22 truncated=0","UG 0 path nodes=3 bytes=23 truncated=0")), "do not sum")
neg("end-count-lie", splice(mut(UFS,"UFSGEO end identified=2 physical=2 logical=0","UFSGEO end identified=1 physical=2 logical=0")), "UFSGEO end")
neg("tail-fields-below-rev", splice(mut(UFS,
    "UG 1 media writecaching=0 lowest_aligned=na logical_per_physical=na optimal_granularity=na",
    "UG 1 media writecaching=0 lowest_aligned=0 logical_per_physical=1 optimal_granularity=na")), "below REV2")
neg("serial-line-injected", splice(UFS[:-1] + ["UG 0 serial SYNTHETIC123"] + UFS[-1:]), "unknown")
neg("bytes-lie", splice(mut(UFS,"B 0 block=4096 last=999 bytes=4096000 ioalign=4096",
    "B 0 block=4096 last=999 bytes=4096001 ioalign=4096")), "bytes=")
neg("present0-nonzero-bytes", splice(mut(UFS,"B 2 block=0 last=0 bytes=0 ioalign=0",
    "B 2 block=0 last=0 bytes=512 ioalign=0")), "present=0")
amb = mut(UFS,"UG 0 node 0 type=2 sub=1 len=12","UG 0 node 0 type=3 sub=2 len=12")
neg("fnv-mismatch", [l if not l.startswith("[probe-v2/check]") else
    re.sub(r"fnv1a32=0x[0-9a-f]+","fnv1a32=0xdeadbeef",l) for l in splice(UFS)], "fnv1a32")
# ambiguous: exact SCSI node added (path rebuilt), identity still claimed
amb = []
for l in UFS:
    if l == "UG 0 path nodes=3 bytes=22 truncated=0": amb.append("UG 0 path nodes=4 bytes=30 truncated=0")
    elif l == "UG 0 node 2 type=127 sub=255 len=4":
        amb += ["UG 0 node 2 type=3 sub=2 len=8", "UG 0 node 3 type=127 sub=255 len=4"]
    else: amb.append(l)
neg("ambiguous-identity-claimed", splice(amb), "identity claimed")
# ordering: UFSGEO block moved after [map/start]
full = splice(UFS)
a = [i for i,l in enumerate(full) if l.startswith("UFSGEO start")][0]
b = [i for i,l in enumerate(full) if l.startswith("[map/start]")][0]
neg("ufsgeo-after-map", refnv(full[:a] + [full[b]] + full[a:b] + full[b+1:]), "after [map/start]")
neg("truncated-mid-ufsgeo", splice(UFS)[:30], "truncated")

print(f"\n{sum(ok for _,ok in res)}/{len(res)} passed")
sys.exit(0 if all(ok for _,ok in res) else 1)
