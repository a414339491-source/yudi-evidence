#!/usr/bin/env python3
"""B: unified parser (v2.2 UFSGEO + F IMAGE containment) full offline regression.
Reuses cont-batch-20261211-1239 c/f/g samples read-only; all outputs here.
No device, no CI. L = documented residual gaps, not parser passes."""
import hashlib, json, re, subprocess, sys
from pathlib import Path
D = Path(__file__).parent; O = D.parent/"cont-batch-20261211-1239"; Y = D.parent
NEW = D/"b-probe-parser-unified-v22.py"; G = O/"g-probe-parser-v22.py"
PAGE = "-- page: press any key (auto in 10s) --"
res = []
def ck(c, n, x=""):
    res.append(bool(c)); print(("ok   " if c else "FAIL ")+n+(f"  {x}" if x else ""))
def fnv(ls):
    h = 0x811c9dc5
    for l in ls:
        for b in (l+"\n").encode(): h = ((h ^ b)*0x01000193) & 0xffffffff
    return h
def recheck(lines):
    body = [l for l in lines if not l.startswith("[probe-v2/check]") and l != "[probe-v2/end]"]
    c = [l for l in body if l != PAGE]
    return body+[f"[probe-v2/check] lines_before={len(c)} fnv1a32=0x{fnv(c):x}", "[probe-v2/end]"]
def run(parser, path, tag):
    j = D/f"b-{tag}.json"
    r = subprocess.run([sys.executable, str(parser), str(path), "--json", str(j),
        "--collection-environment", "offline B test, not device"], capture_output=True, text=True)
    return r, (json.loads(j.read_text()) if j.exists() else {})
def synth(name, lines):
    p = D/f"b-{name}.txt"; p.write_text("\n".join(recheck(lines))+"\n"); return p

for name, p, h in [
    ("v21 original", Y/"adt-probe-batch2-20261211/probe_parser_v21.py",
     "ad258302e7c08a9ab0284424fb61209f5539bbfd1ef21dc489a4766dca7046f6"),
    ("f xcheck copy", O/"f-probe-parser-v21-image-xcheck.py",
     "e635992ad8314449fac54bb64c6f7be8b78b30c9736373e4c1787b7cd89a13e1"),
    ("g v22", G, "efcac4d2c650d60ceb9294f794b06f6eab99889716377512b36842b4e8262f9d")]:
    ck(hashlib.sha256(p.read_bytes()).hexdigest() == h, f"P0 {name} untouched")
ck("not contained" not in G.read_text(), "P0 v2.2 indeed lacked IMAGE containment")

# positives: v2 / v2.1 / v2.2 + F interior + G synthetic UFS
pos = [("v2regress", Y/"probe-v2-20261211/qemu-probe-section.txt"),
       ("c-qemu", O/"c-qemu-serial.log"), ("c-host", O/"c-host-fdt.txt"),
       ("g-qemu", O/"g-qemu-section.txt"), ("g-synth-ufs", O/"g-synth-ufs.txt"),
       ("f-inside-not-equal", O/"f-inside-not-equal.txt")]
got = {}
for tag, src in pos:
    r, d = run(NEW, src, tag); got[tag] = d
    ck(r.returncode == 0 and d.get("valid") is True, f"P {tag} valid",
       f"rc={r.returncode} ver={d.get('probe_version')} errors={d.get('errors')}")
ck(got["v2regress"].get("probe_version") == "2", "P v2 version kept")
ck(got["c-qemu"].get("ufs_geometry") == "missing", "P v2.1 ufs_geometry=missing")
ck(got["g-qemu"]["ufs_geometry"]["provider_ready"] is False
   and got["g-qemu"]["ufs_geometry"]["valid"], "P v2.2 UFSGEO valid, provider_ready=false")
# no behavioural drift vs G on valid logs: byte-identical parsed JSON
for tag, src in [("c-qemu", O/"c-qemu-serial.log"), ("g-qemu", O/"g-qemu-section.txt")]:
    _, dg = run(G, src, tag+"-g-baseline")
    ck(dg == got[tag], f"P {tag} JSON identical to g v2.2 parser")

# all stored c/g negatives still refused
for pre in ("c", "g"):
    negs = sorted(O.glob(f"{pre}-neg-*.txt"))
    for p in negs:
        r, d = run(NEW, p, f"{pre}-neg-"+p.stem.split("-neg-",1)[1])
        ck(r.returncode != 0 and d.get("valid") is False, f"N {p.name} still refused", f"rc={r.returncode}")
    print(f"     {pre}-neg count={len(negs)}")

# the gap, v2.1 frame: G accepts, unified refuses
r0, d0 = run(G, O/"c-lim-image-base-refnv.txt", "g-accepts-forged-base")
ck(r0.returncode == 0 and d0.get("valid") is True, "B baseline: g v2.2 ACCEPTS forged IMAGE base 0x10000000")
for tag, src, needle in [("c-lim-image-now-refused", O/"c-lim-image-base-refnv.txt", "not contained"),
                         ("f-overflow-1b", O/"f-overflow-1b.txt", "not contained"),
                         ("f-wrong-type", O/"f-wrong-type.txt", "not contained")]:
    r, d = run(NEW, src, tag)
    ck(r.returncode != 0 and needle in "; ".join(d.get("errors", [])), f"N {tag} refused",
       "; ".join(d.get("errors", []))[:160])

# new v2.2-frame and edge cases (FNV recomputed: refusal must come from the check)
q = (O/"c-qemu-section.txt").read_text().splitlines()
g = (O/"g-qemu-section.txt").read_text().splitlines()
IMG_C = "IMAGE base=0x7c73a000 size=155648 code_type=1 data_type=2"
IMG_G = "IMAGE base=0x7c739000 size=159744 code_type=1 data_type=2"
assert IMG_C in q and IMG_G in g
cases = [
 ("v22-forged-base", [l.replace(IMG_G, "IMAGE base=0x10000000 size=159744 code_type=1 data_type=2") for l in g], False, "not contained"),
 ("v22-overflow-1b", [l.replace(IMG_G, "IMAGE base=0x7c739000 size=159745 code_type=1 data_type=2") for l in g], False, "not contained"),
 ("v22-inside-not-equal", [l.replace(IMG_G, "IMAGE base=0x7c73a000 size=100000 code_type=1 data_type=2") for l in g], True, ""),
 ("v22-image-absent", [l.replace(IMG_G, "IMAGE absent") for l in g], True, ""),
 ("v21-image-absent", [l.replace(IMG_C, "IMAGE absent") for l in q], True, ""),
 ("size-zero", [l.replace(IMG_C, "IMAGE base=0x7c73a000 size=0 code_type=1 data_type=2") for l in q], False, "not positive"),
 ("base-1b-before-entry", [l.replace(IMG_C, "IMAGE base=0x7c739fff size=155648 code_type=1 data_type=2") for l in q], False, "not contained"),
]
# no map entries at all (counts fixed up so only containment can object)
nomap = []
for l in q:
    if l.startswith("M type="): continue
    l = re.sub(r"(\[map/start\] status=0x0) bytes=\d+", r"\1 bytes=0", l)
    l = re.sub(r"\[map/end\] entries=\d+ conventional_pages=\d+ largest_conventional_pages=\d+",
               "[map/end] entries=0 conventional_pages=0 largest_conventional_pages=0", l)
    nomap.append(l)
cases.append(("no-map-entries", nomap, False, "containment unverifiable"))
# IMAGE straddling two adjacent type1 entries (split 38p into 19+19, counts fixed)
split = []
for l in q:
    if l == "M type=1 start=0x7c73a000 pages=38 attr=0x8":
        split += ["M type=1 start=0x7c73a000 pages=19 attr=0x8",
                  "M type=1 start=0x7c74d000 pages=19 attr=0x8"]; continue
    l = l.replace("bytes=1776", "bytes=1824").replace("entries=37", "entries=38")
    split.append(l)
cases.append(("straddles-two-type1", split, False, "not contained"))
for name, lines, want_valid, needle in cases:
    r, d = run(NEW, synth(name, lines), name)
    errs = "; ".join(d.get("errors", []))
    if want_valid:
        ck(r.returncode == 0 and d.get("valid") is True, f"P {name} valid", errs[:160])
    else:
        ck(r.returncode != 0 and d.get("valid") is False and needle in errs,
           f"N {name} refused", errs[:200])

# residual limitations carried over explicitly (accepted != pass)
for tag, src, note in [
    ("lim-base-plus-type", O/"f-lim-base-plus-type.txt", "code_type has no redundant source"),
    ("lim-firmware-rev", O/"c-lim-firmware-rev-refnv.txt", "firmware_rev has no redundant source")]:
    r, d = run(NEW, src, tag)
    ck(r.returncode == 0 and d.get("valid") is True, f"L {tag} STILL accepted ({note})")

print(f"\nTOTAL {sum(res)}/{len(res)} as expected (L = documented gaps, not parser passes)")
sys.exit(0 if all(res) else 1)
