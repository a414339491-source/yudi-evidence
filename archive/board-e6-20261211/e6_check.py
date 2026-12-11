#!/usr/bin/env python3
"""yudi E6 offline intersection checker (2026-12-11).

Static mode (default): parse on-record sources directly (stock reserved-memory
JSON, PlatformMemoryMapLib rows as quoted in HOB evidence, sm8475.dsc PCDs)
and intersect the inherited sm8475 pool / both stacks / FD against fixed stock
ranges, plus the 8 overlapping Conventional rows. Inherited values are NOT
reviewed yudi values; a clean remainder is NOT availability (dynamic pools,
DRAM bounds, payload, protection unknown). No candidate address is proposed.

Runtime mode:  e6_check.py --runtime evidence.json
Input contract v1 (all addresses int or "0x.." string; ranges [base,size]):
{
 "source": "real-device probe v2 ... (free text, required)",
 "dram": [[base,size], ...],                      # E1 runtime /memory
 "reserved": [{"name":str,"base":..,"size":..,"no_map":bool}, ...],  # E1+E2 full runtime reserved-memory incl. dynamic pools + trust_ui_vm
 "payload": {"fdt":[base,size], "initrd":[base,end]},                # E3 (initrd end exclusive)
 "framebuffer": [base,size],                      # E3 GOP base + stride*height bytes
 "fd": [base,size],                               # E3 actual FD placement
 "proposed": {                                    # supplied by reviewers, never chosen here
   "pool_base":.., "pool_size":.., "stack_size":..,
   "sp_stack_base":.., "sp_stack_size":..},
 "conventional_rows": [{"name":str,"base":..,"size":..}, ...]
}
Exit 0 only if: pool+declared tail stack, actual SP stack, FD, payload and
framebuffer are pairwise disjoint as required, pool/stacks/FD/payload lie in
DRAM, none of pool/stacks touch any reserved range, and no conventional row
touches reserved/pool/stacks/FD/framebuffer (payload carve-out is reported,
not auto-passed: a row containing payload must be split before re-check).
Missing/empty required field = FAIL (unknown is not clean).
"""
import json, re, sys
from pathlib import Path

H = Path.home() / "workspace/yudi-prep"
STOCK = H / "stock-dtb-source-20261210/stock-dtb-source-evidence-20261210.txt"
HOBEV = H / "unixnu-hob-memory-review-20261210/work/evidence-remote.txt"
DSC = H / "board-entry-build-20261211/orig/Platform/Qualcomm/sm8475/sm8475.dsc"

def hx(n): return f"0x{n:X}"
def inter(a, b):
    s, e = max(a[0], b[0]), min(a[1], b[1])
    return (s, e) if e > s else None
def show(r): return f"[{hx(r[0])},{hx(r[1])}) size={hx(r[1]-r[0])}"
def num(v): return int(v, 0) if isinstance(v, str) else int(v)

def stock_ranges():
    t = STOCK.read_text()
    i = t.index('{\n  "/reserved-memory"')
    obj, _ = json.JSONDecoder().raw_decode(t[i:])
    fixed, dynamic = [], []
    for path, props in obj.items():
        if path == "/reserved-memory": continue
        name = path.split("/")[-1]
        if "reg" in props:
            c = [int(x, 16) for x in props["reg"]]
            base, size = (c[0] << 32) | c[1], (c[2] << 32) | c[3]
            fixed.append((name, (base, base + size), "no-map" in props))
        else:
            dynamic.append((name, "no-map" in props))
    # entry40, stock report L3494-3496 verbatim reg values
    extra = [("entry40/cont_splash", (0xB8000000, 0xB8000000 + 0x2B00000), False),
             ("entry40/ramoops", (0xA7000000, 0xA7000000 + 0x400000), False),
             ("entry40/disp_rdump(2cell)", (0xB8000000, 0xB8000000 + 0x1400000), False)]
    return fixed, dynamic, extra

def fw_rows():
    rows = []
    pat = re.compile(r'^(\d+):\s*\{"([^"]+)",\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+),\s*(\w+),\s*(\w+),\s*(\w+),\s*(\w+),')
    for line in HOBEV.read_text().splitlines():
        m = pat.match(line)
        if m:
            ln, name, a, l, opt, rt, ra, mt = m.groups()
            a, l = int(a, 16), int(l, 16)
            rows.append(dict(line=int(ln), name=name, r=(a, a + l), opt=opt, mt=mt))
    return rows

def pcds():
    t = DSC.read_text(); out = {}
    for k in ("PcdUefiMemPoolBase","PcdUefiMemPoolSize","PcdPrePiStackBase",
              "PcdPrePiStackSize","PcdSystemMemoryBase","PcdSystemMemorySize",
              "PcdDeviceTreeStore","PcdMipiFrameBufferAddress"):
        m = re.search(rf"\.{k}\|(0x[0-9A-Fa-f]+)", t)
        out[k] = int(m.group(1), 16) if m else None
    return out

def report_subject(label, r, targets):
    hits = [(n, inter(r, tr), nm) for n, tr, nm in targets if inter(r, tr)]
    total = sum(h[1][1] - h[1][0] for h in hits)
    print(f"{label} {show(r)} hits={len(hits)} intersected_bytes={hx(total)}")
    for n, h, nm in hits:
        print(f"    x {n}{' [no-map]' if nm else ''} {show(h)}")
    return hits

def static():
    fixed, dynamic, extra = stock_ranges()
    rows, p = fw_rows(), pcds()
    print(f"stock fixed={len(fixed)} no_map={sum(nm for _,_,nm in fixed)} dynamic_no_reg={len(dynamic)} entry40={len(extra)}")
    print("dynamic:", ", ".join(n + ("(no-map)" if nm else "") for n, nm in dynamic))
    print(f"fw rows={len(rows)} conv={sum(r['mt']=='Conv' for r in rows)}")
    print("PCDs (inherited sm8475, NOT reviewed yudi):", {k: (hx(v) if v is not None else None) for k, v in p.items()})
    pool = (p["PcdUefiMemPoolBase"], p["PcdUefiMemPoolBase"] + p["PcdUefiMemPoolSize"])
    tail = (pool[1] - p["PcdPrePiStackSize"], pool[1])          # Pi.c:63 declared
    hobfree = (pool[0], tail[0])                                # HobConstructor bottom..top
    sp = (p["PcdPrePiStackBase"], p["PcdPrePiStackBase"] + p["PcdPrePiStackSize"])  # asm zero+SP
    fd = (0xCE000000, 0xCE000000 + 0x2000000)                   # BootShim -DUEFI_BASE/SIZE, table L50
    targets = fixed + extra
    print("\n== subjects vs fixed stock (36 no-map + entry40 3; splash/rdump overlap each other) ==")
    for label, r in [("POOL whole", pool), ("HOB list+heap free span", hobfree),
                     ("DECLARED tail stack (Pi.c:63/BuildStackHob)", tail),
                     ("ACTUAL SP stack (asm zero+SP, outside pool)", sp),
                     ("FD BootShim dest", fd)]:
        report_subject(label, r, targets)
    print("\n== pairwise subjects ==")
    subs = [("pool", pool), ("sp_stack", sp), ("fd", fd),
            ("cont_splash", extra[0][1]), ("ramoops", extra[1][1])]
    for i in range(len(subs)):
        for j in range(i + 1, len(subs)):
            h = inter(subs[i][1], subs[j][1])
            print(f"{subs[i][0]} x {subs[j][0]}: {show(h) if h else 'disjoint'}")
    print(f"pool row in table: {[ (r['line'],r['name'],r['mt']) for r in rows if r['r']==pool]}")
    print(f"sp stack row in table: {[ (r['line'],r['name'],r['mt']) for r in rows if r['r']==sp]}")
    print(f"system memory PCD span {show((p['PcdSystemMemoryBase'], p['PcdSystemMemoryBase']+p['PcdSystemMemorySize']))} (inherited, not DRAM evidence)")
    print("\n== Conventional rows vs fixed stock ==")
    n8 = 0
    for r in rows:
        if r["mt"] != "Conv": continue
        hits = [(n, inter(r["r"], tr), nm) for n, tr, nm in targets if inter(r["r"], tr)]
        tot = sum(h[1][1] - h[1][0] for h in hits)
        if hits: n8 += 1
        print(f"L{r['line']} {r['name']}/{r['opt']} {show(r['r'])} hits={len(hits)} "
              f"intersected={hx(tot)} ({tot/(r['r'][1]-r['r'][0])*100:.1f}% of row) "
              f"remainder_bytes={hx(r['r'][1]-r['r'][0]-tot)} [remainder != available]")
        for n, h, nm in hits:
            print(f"    x {n}{' [no-map]' if nm else ''} {show(h)}")
    print(f"\nconv rows overlapping fixed stock: {n8}")
    print("UNKNOWN (not in any static source): DRAM bounds, 16 dynamic pools + trust_ui_vm,")
    print("ABL load/x0/FDT/initrd, real GOP, UEFI-stage reuse/protection, secondary-core entry.")
    return 0

def runtime(path):
    d = json.loads(Path(path).read_text())
    fails = []
    def need(k):
        if not d.get(k): fails.append(f"missing/empty {k}"); return None
        return d[k]
    for k in ("source","dram","reserved","payload","framebuffer","fd","proposed","conventional_rows"): need(k)
    if fails:
        print("FAIL", "; ".join(fails)); return 1
    print("source:", d["source"])
    dram = [(num(a), num(a) + num(s)) for a, s in d["dram"]]
    res = [(x["name"], (num(x["base"]), num(x["base"]) + num(x["size"])), bool(x.get("no_map"))) for x in d["reserved"]]
    pr = d["proposed"]
    pool = (num(pr["pool_base"]), num(pr["pool_base"]) + num(pr["pool_size"]))
    tail = (pool[1] - num(pr["stack_size"]), pool[1])
    sp = (num(pr["sp_stack_base"]), num(pr["sp_stack_base"]) + num(pr["sp_stack_size"]))
    fd = (num(d["fd"][0]), num(d["fd"][0]) + num(d["fd"][1]))
    fb = (num(d["framebuffer"][0]), num(d["framebuffer"][0]) + num(d["framebuffer"][1]))
    fdt = (num(d["payload"]["fdt"][0]), num(d["payload"]["fdt"][0]) + num(d["payload"]["fdt"][1]))
    initrd = (num(d["payload"]["initrd"][0]), num(d["payload"]["initrd"][1]))
    if initrd[1] <= initrd[0]: fails.append("initrd end<=start")
    subs = [("pool", pool), ("sp_stack", sp), ("fd", fd), ("framebuffer", fb), ("fdt", fdt), ("initrd", initrd)]
    print(f"declared tail stack {show(tail)} (inside pool by construction: {pool[0]<=tail[0] and tail[1]<=pool[1]})")
    for n, r in subs:
        if n != "framebuffer" and not any(a <= r[0] and r[1] <= b for a, b in dram):
            fails.append(f"{n} not wholly in one DRAM range")
    for i in range(len(subs)):
        for j in range(i + 1, len(subs)):
            if inter(subs[i][1], subs[j][1]): fails.append(f"{subs[i][0]} x {subs[j][0]}")
    for n, r in subs[:3]:
        for rn, rr, _ in res:
            if inter(r, rr): fails.append(f"{n} x reserved {rn}")
    for row in d["conventional_rows"]:
        r = (num(row["base"]), num(row["base"]) + num(row["size"]))
        if not any(a <= r[0] and r[1] <= b for a, b in dram): fails.append(f"row {row['name']} not in DRAM")
        for rn, rr, _ in res:
            if inter(r, rr): fails.append(f"row {row['name']} x reserved {rn}")
        for n, sr in subs:
            if n == "pool" and r == pool: continue  # DXE-heap row may be exactly the pool
            if inter(r, sr): fails.append(f"row {row['name']} x {n} (split/carve before re-check)")
    if fails:
        print("FAIL:"); [print(" -", f) for f in fails]; return 1
    print("PASS: all supplied ranges disjoint and in DRAM (evidence quality is the caller's gate)")
    return 0

if __name__ == "__main__":
    sys.exit(runtime(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "--runtime" else static())
