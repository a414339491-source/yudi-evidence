#!/usr/bin/env python3
import importlib.util, pathlib, sys
p = pathlib.Path(__file__).with_name("d-ufs-geometry.py")
s = importlib.util.spec_from_file_location("g", p); g = importlib.util.module_from_spec(s); s.loader.exec_module(g)

# Synthetic only: invented sizes, no Pong/yudi values.
def base():
    return [
 "BLOCKIO handles status=0x0 count=3 (geometry only, no content read)",
 "B 0 id=1 rev=0x2001f present=1 removable=0 logical=0 readonly=0",
 "B 0 block=4096 last=999 bytes=4096000 ioalign=4096",
 "B 1 id=1 rev=0x2001f present=1 removable=0 logical=0 readonly=0",
 "B 1 block=4096 last=99 bytes=409600 ioalign=0",
 "B 2 id=1 rev=0x2001f present=1 removable=0 logical=1 readonly=0",
 "B 2 block=4096 last=49 bytes=204800 ioalign=0",
 "UFSGEO start handles=3 tier=A",
 "UG 0 media writecaching=1 lowest_aligned=0 logical_per_physical=1 optimal_granularity=32",
 "UG 0 path nodes=3 bytes=22 truncated=0",
 "UG 0 node 0 type=2 sub=1 len=12",
 "UG 0 node 1 type=3 sub=25 len=6",
 "UG 0 node 2 type=127 sub=255 len=4",
 "UG 0 ufs pun=0 lun=0",
 "UG 0 proto blockio2=0 diskio=1 partinfo=0 sfs=0 diskinfo=0",
 "UG 1 media writecaching=0 lowest_aligned=0 logical_per_physical=1 optimal_granularity=8",
 "UG 1 path nodes=3 bytes=22 truncated=0",
 "UG 1 node 0 type=2 sub=1 len=12",
 "UG 1 node 1 type=3 sub=25 len=6",
 "UG 1 node 2 type=127 sub=255 len=4",
 "UG 1 ufs pun=0 lun=1",
 "UG 1 proto blockio2=0 diskio=1 partinfo=0 sfs=0 diskinfo=0",
 "UG 2 media writecaching=1 lowest_aligned=0 logical_per_physical=1 optimal_granularity=32",
 "UG 2 path nodes=4 bytes=64 truncated=0",
 "UG 2 node 0 type=2 sub=1 len=12",
 "UG 2 node 1 type=3 sub=25 len=6",
 "UG 2 node 2 type=4 sub=1 len=42",
 "UG 2 node 3 type=127 sub=255 len=4",
 "UG 2 ufs pun=0 lun=0",
 "UG 2 proto blockio2=0 diskio=1 partinfo=1 sfs=1 diskinfo=0",
 "UFSGEO end identified=2 physical=2 logical=1",
    ]

def mut(lines, old, new=None):
    out=[]
    for x in lines:
        if x==old:
            if new: out.append(new)
        else: out.append(x)
    return out

cases=[]
def case(name, lines, ok, needle=None):
    r=g.validate(lines)
    good = r["valid"]==ok and (needle is None or any(needle in e for e in r["errors"]+r["missing"]))
    cases.append((name,good,r))
    print(("PASS " if good else "FAIL ")+name+("" if good else f" errors={r['errors']}"))

B=base()
case("synthetic 2 LUN + logical valid", B, True)
r=g.validate(B)
case("geometry never provider_ready", B, True)
assert r["provider_ready"] is False
case("missing main-LUN hard gate kept", B, True, "main-LUN adjudication")
case("missing max-transfer hard gate kept", B, True, "max transfer")
case("capacity overflow refused", mut(B,"B 0 block=4096 last=999 bytes=4096000 ioalign=4096",
     f"B 0 block=4096 last={(1<<62)} bytes=0 ioalign=4096"), False, "overflow")
case("last+1 overflow refused", mut(B,"B 0 block=4096 last=999 bytes=4096000 ioalign=4096",
     f"B 0 block=4096 last={(1<<64)-1} bytes=0 ioalign=4096"), False, "last+1")
case("bytes mismatch refused", mut(B,"B 0 block=4096 last=999 bytes=4096000 ioalign=4096",
     "B 0 block=4096 last=999 bytes=4096001 ioalign=4096"), False, "bytes=")
case("non-pow2 block refused", mut(B,"B 0 block=4096 last=999 bytes=4096000 ioalign=4096",
     "B 0 block=3000 last=999 bytes=3000000 ioalign=0"), False, "power-of-two")
case("missing UG media refused", mut(B,"UG 0 media writecaching=1 lowest_aligned=0 logical_per_physical=1 optimal_granularity=32"), False, "missing field group ug_media")
case("missing path line refused", mut(B,"UG 0 path nodes=3 bytes=22 truncated=0"), False, "missing path")
case("missing handle refused", mut(B,"B 1 id=1 rev=0x2001f present=1 removable=0 logical=0 readonly=0"), False)
case("duplicate physical LUN refused", mut(B,"UG 1 ufs pun=0 lun=1","UG 1 ufs pun=0 lun=0"), False, "duplicate physical")
case("identity without UFS node refused", mut(B,"UG 0 node 1 type=3 sub=25 len=6","UG 0 node 1 type=3 sub=10 len=6"), False, "without exact")
case("rev2 field below revision refused", mut(B,"B 0 id=1 rev=0x2001f present=1 removable=0 logical=0 readonly=0",
     "B 0 id=1 rev=0x10000 present=1 removable=0 logical=0 readonly=0"), False, "below REV2")
case("path sum mismatch refused", mut(B,"UG 0 path nodes=3 bytes=22 truncated=0","UG 0 path nodes=3 bytes=23 truncated=0"), False, "do not sum")
case("bad end node refused", mut(B,"UG 0 node 2 type=127 sub=255 len=4","UG 0 node 2 type=1 sub=1 len=4"), False, "end node")
case("end counts lie refused", mut(B,"UFSGEO end identified=2 physical=2 logical=1","UFSGEO end identified=3 physical=2 logical=1"), False, "computed")
case("unparsed UG line refused", B+["UG 0 serial=XYZ"], False, "unparsed")
# SCSI-form firmware + old revision with na fields
S=base()
S=mut(S,"B 0 id=1 rev=0x2001f present=1 removable=0 logical=0 readonly=0","B 0 id=1 rev=0x10000 present=1 removable=0 logical=0 readonly=0")
S=mut(S,"UG 0 media writecaching=1 lowest_aligned=0 logical_per_physical=1 optimal_granularity=32","UG 0 media writecaching=1 lowest_aligned=na logical_per_physical=na optimal_granularity=na")
S=mut(S,"UG 0 path nodes=3 bytes=22 truncated=0","UG 0 path nodes=3 bytes=24 truncated=0")
S=mut(S,"UG 0 node 1 type=3 sub=25 len=6","UG 0 node 1 type=3 sub=2 len=8")
S=mut(S,"UG 0 ufs pun=0 lun=0","UG 0 scsi pun=0 lun=0")
case("SCSI node + old rev na valid", S, True)
# no identity at all: valid transcription, hard missing
N=[x for x in B if not x.startswith(("UG 0 ufs","UG 1 ufs","UG 2 ufs"))]
N=mut(N,"UFSGEO end identified=2 physical=2 logical=1","UFSGEO end identified=0 physical=2 logical=1")
case("unidentified disks valid but missing", N, True, "no identified physical LUN")

print(f"{sum(c[1] for c in cases)}/{len(cases)} passed")
sys.exit(0 if all(c[1] for c in cases) else 1)
