#!/usr/bin/env python3
"""yudi B2: re-run E6 static conflicts with the official-source table merged in.

Sources parsed directly (no prior script executed):
- pr-follow-20261211-1202/forbidden-dynamic-table.txt
  (36 fixed: official cape 36/36 == V14 reg+no-map, diff 0;
   ramoops: official xiaomi-sm8475-common.dtsi exact == entry40;
   cont_splash/disp_rdump: package evidence only, overlap each other;
   mpss: overlay status=disabled but NOT freed -- kept forbidden;
   16 dynamic/no-static-reg: placement unknown, blank != available)
- inherited sm8475.dsc PCDs (pool/stacks/DT store/FB; NOT reviewed yudi values)
- PlatformMemoryMapLib rows as quoted in HOB evidence (inherited)

Intersected bytes use interval UNION so splash/rdump overlap never double
counts. No candidate/replacement address is proposed. A zero hit against the
fixed table is NOT availability (dynamic pools, DRAM, payload, protection
unknown). Runtime occupancy evidence = 0.
"""
import re, sys
from pathlib import Path

H = Path.home() / "workspace/yudi-prep"
TABLE = H / "pr-follow-20261211-1202/forbidden-dynamic-table.txt"
HOBEV = H / "unixnu-hob-memory-review-20261210/work/evidence-remote.txt"
DSC = H / "board-entry-build-20261211/orig/Platform/Qualcomm/sm8475/sm8475.dsc"

def hx(n): return f"0x{n:X}"
def inter(a, b):
    s, e = max(a[0], b[0]), min(a[1], b[1])
    return (s, e) if e > s else None
def show(r): return f"[{hx(r[0])},{hx(r[1])}) size={hx(r[1]-r[0])}"
def union_bytes(rs):
    tot = 0; cur = None
    for s, e in sorted(rs):
        if cur is None: cur = [s, e]
        elif s <= cur[1]: cur[1] = max(cur[1], e)
        else: tot += cur[1]-cur[0]; cur = [s, e]
    return tot + (cur[1]-cur[0] if cur else 0)

def parse_table():
    fixed, extra, dynamic, section = [], [], [], None
    pat = re.compile(r"^(\S+) base=(0x[0-9A-Fa-f]+) size=(0x[0-9A-Fa-f]+)( no_map=True)?")
    for line in TABLE.read_text().splitlines():
        if line.startswith("FIXED FORBIDDEN"): section = "fixed"; continue
        if line.startswith("DYNAMIC"): section = "dynamic"; continue
        if not line.strip(): continue
        m = pat.match(line)
        if section == "fixed" and m:
            name, b, s, nm = m.groups(); b, s = int(b,16), int(s,16)
            (extra if name.startswith("entry40/") else fixed).append(
                (name, (b, b+s), bool(nm), line))
        elif section == "dynamic":
            dynamic.append(line.strip())
    return fixed, extra, dynamic

def pcds():
    t = DSC.read_text(); out = {}
    for k in ("PcdUefiMemPoolBase","PcdUefiMemPoolSize","PcdPrePiStackBase",
              "PcdPrePiStackSize","PcdSystemMemoryBase","PcdSystemMemorySize",
              "PcdDeviceTreeStore","PcdMipiFrameBufferAddress"):
        m = re.search(rf"\.{k}\|(0x[0-9A-Fa-f]+)", t)
        out[k] = int(m.group(1),16) if m else None
    return out

def fw_rows():
    rows = []
    pat = re.compile(r'^(\d+):\s*\{"([^"]+)",\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+),\s*(\w+),\s*(\w+),\s*(\w+),\s*(\w+),')
    for line in HOBEV.read_text().splitlines():
        m = pat.match(line)
        if m:
            ln,name,a,l,opt,rt,ra,mt = m.groups(); a,l = int(a,16),int(l,16)
            rows.append(dict(line=int(ln),name=name,r=(a,a+l),opt=opt,mt=mt))
    return rows

def report(label, r, targets):
    hits = [(n, inter(r,tr), nm) for n,tr,nm,_ in targets if inter(r,tr)]
    u = union_bytes([h[1] for h in hits])
    print(f"{label} {show(r)} hits={len(hits)} union_intersected={hx(u)}"
          f" ({u/(r[1]-r[0])*100:.1f}%)")
    for n,h,nm in hits: print(f"    x {n}{' [no-map]' if nm else ''} {show(h)}")
    return hits, u

def main():
    tests = []
    def check(name, cond):
        tests.append((name, bool(cond))); print(f"TEST {'PASS' if cond else 'FAIL'} {name}")
    # interval-logic selftests (synthetic, not yudi)
    check("union overlap no double count", union_bytes([(0,10),(5,12)]) == 12)
    check("union disjoint", union_bytes([(0,4),(10,13)]) == 7)
    check("adjacent half-open disjoint", inter((0,4),(4,8)) is None)

    fixed, extra, dynamic = parse_table()
    p, rows = pcds(), fw_rows()
    print(f"\nofficial table: fixed={len(fixed)} no_map={sum(nm for _,_,nm,_ in fixed)} "
          f"entry40={len(extra)} dynamic_no_reg={len(dynamic)}")
    print("dynamic:", ", ".join(dynamic))
    for n,r,nm,raw in extra: print(f"extra {n} {show(r)}  # {raw.split('(',1)[-1].rstrip(')')}")
    check("36 fixed all no-map", len(fixed)==36 and all(nm for _,_,nm,_ in fixed))
    check("16 dynamic", len(dynamic)==16)
    mpss = [x for x in fixed if x[0].startswith("mpss_region")]
    check("mpss retained forbidden despite disabled", len(mpss)==1 and mpss[0][1]==(0x8BC00000,0x8BC00000+0x13200000))
    ram = [x for x in extra if "ramoops" in x[0]][0]
    check("ramoops official 4MiB in table", ram[1]==(0xA7000000,0xA7400000))
    splash = [x for x in extra if "cont_splash" in x[0]][0]
    rdump = [x for x in extra if "disp_rdump" in x[0]][0]
    check("splash/rdump overlap (package-only)", inter(splash[1],rdump[1])==(0xB8000000,0xB9400000))
    # fixed ranges pairwise: report any internal overlap, do not assume
    ov = [(a[0],b[0]) for i,a in enumerate(fixed) for b in fixed[i+1:] if inter(a[1],b[1])]
    print(f"fixed-36 internal overlaps={len(ov)} {ov}")
    print(f"fixed-36 union bytes={hx(union_bytes([r for _,r,_,_ in fixed]))}; "
          f"+ramoops={hx(union_bytes([r for _,r,_,_ in fixed]+[ram[1]]))} "
          f"(ramoops adds {hx(union_bytes([r for _,r,_,_ in fixed]+[ram[1]])-union_bytes([r for _,r,_,_ in fixed]))})")

    print("PCDs (inherited sm8475, NOT reviewed yudi):",
          {k:(hx(v) if v is not None else None) for k,v in p.items()})
    pool = (p["PcdUefiMemPoolBase"], p["PcdUefiMemPoolBase"]+p["PcdUefiMemPoolSize"])
    tail = (pool[1]-p["PcdPrePiStackSize"], pool[1])
    hobfree = (pool[0], tail[0])
    sp = (p["PcdPrePiStackBase"], p["PcdPrePiStackBase"]+p["PcdPrePiStackSize"])
    fd = (0xCE000000, 0xCE000000+0x2000000)  # BootShim dest, on record E6
    targets = fixed + extra
    print("\n== subjects vs official-merged table (36 no-map + ramoops official + splash/rdump package-only) ==")
    res = {}
    for label, r in [("POOL whole",pool),("HOB list+heap free span",hobfree),
                     ("DECLARED tail stack (Pi.c:63)",tail),
                     ("ACTUAL SP stack (asm zero+SP)",sp),("FD BootShim dest",fd)]:
        res[label] = report(label, r, targets)
    check("pool conflict unchanged 0x35C0000/5 hits",
          res["POOL whole"][1]==0x35C0000 and len(res["POOL whole"][0])==5)
    check("SP stack 100% camera", res["ACTUAL SP stack (asm zero+SP)"][1]==0x40000
          and "camera" in res["ACTUAL SP stack (asm zero+SP)"][0][0][0])
    check("tail stack 0 fixed hits (not availability)", res["DECLARED tail stack (Pi.c:63)"][1]==0)
    check("FD 0 fixed hits (one screen only)", res["FD BootShim dest"][1]==0)

    print("\n== cdsp old DT-store slot ==")
    slot = p["PcdDeviceTreeStore"]
    owners = [(n,r) for n,r,nm,_ in targets if r[0] <= slot < r[1]]
    print(f"PcdDeviceTreeStore={hx(slot)} (point; store size not in sources read, not guessed)")
    for n,r in owners: print(f"    inside {n} {show(r)} offset={hx(slot-r[0])} room_to_end={hx(r[1]-slot)}")
    check("cdsp slot inside cdsp_secure_heap no-map",
          len(owners)==1 and "cdsp_secure_heap" in owners[0][0])
    # disabled-mpss sensitivity: shown only to prove it changes nothing here; NOT a release
    nompss = [x for x in targets if not x[0].startswith("mpss_region")]
    print("\nsensitivity (arithmetic only, mpss NOT freed): pool/SP/tail/FD/slot hits "
          "with mpss row removed =",
          [len([1 for n,tr,_,_ in nompss if inter(r,tr)]) for r in (pool,sp,tail,fd)],
          "slot owners=", len([1 for n,r,_,_ in nompss if r[0]<=slot<r[1]]),
          "-> three conflicts do not involve mpss; L27 still judged WITH mpss forbidden")

    print("\n== Conventional rows vs official-merged table ==")
    n8 = 0; pct = {}
    for r in rows:
        if r["mt"] != "Conv": continue
        hits = [(n, inter(r["r"],tr), nm) for n,tr,nm,_ in targets if inter(r["r"],tr)]
        u = union_bytes([h[1] for h in hits]); pct[r["line"]] = u
        if hits: n8 += 1
        print(f"L{r['line']} {r['name']}/{r['opt']} {show(r['r'])} hits={len(hits)} "
              f"union={hx(u)} ({u/(r['r'][1]-r['r'][0])*100:.1f}%) [remainder != available]")
        for n,h,nm in hits: print(f"    x {n}{' [no-map]' if nm else ''} {show(h)}")
    print(f"conv rows overlapping: {n8}")
    check("8 conv rows overlap, L19/L23/L27/L33 full",
          n8==8 and pct[19]==0x30000 and pct[23]==0x2F00000 and pct[27]==0x10C00000 and pct[33]==0x27000)
    check("L39 == pool conflict", pct[39]==0x35C0000)

    print("\nUNKNOWN/UNVERIFIED: DRAM bounds, 16 dynamic placements, ABL load/x0/FDT/initrd,")
    print("real GOP/FB, UEFI-stage reuse/protection (incl. mpss disabled actual occupancy),")
    print("secondary-core entry, splash/rdump runtime final values. Runtime evidence=0.")
    ok = sum(c for _,c in tests)
    print(f"\ntests {ok}/{len(tests)}")
    return 0 if ok == len(tests) else 1

if __name__ == "__main__":
    sys.exit(main())
