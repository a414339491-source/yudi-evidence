#!/usr/bin/env python3
"""Synthetic/offline joint tests, GOPX-pin repair copy (cont-20261211-1446
line D, UNAPPROVED). Copy of cont-20261211-1439/b-probe-parser/test_joint.py
(18617 B, sha256 6fb2ed3c9f40bcf50c9e15d81b792a2be9d2de7350c508b903d80307d6bbc4f4),
original untouched: GOPX now comes from joint_gate_pinned.PINNED instead of
a bare path load, the four in-case shells (also previously read unpinned)
are full-hash+bytes pinned below, and P01-P12 prove drift STOPs. Mutants
are temporary copies only; no in-case file is ever written. Shells are the in-case QEMU/host
sections with recomputed FNV; USBP/GOPX values are invented. No device,
no MMIO, not hardware evidence. Characterization cases (HOLE) assert what
a pinned parser actually does today, so a future fix breaks them loudly."""
import hashlib
import json
import tempfile
import sys
from pathlib import Path

HERE = Path(__file__).parent
R = HERE.parents[1]
sys.path.insert(0, str(HERE))
import joint_gate_pinned as J

mods, stop = J._load()
assert stop is None, stop
v, u2, u1, inv = mods["unified_v22"], mods["usbp2"], mods["usbp1"], mods["inventory"]
g = mods["gopx"]   # pinned in the gate; never loaded by bare path here
PAGE = v.PAGE
cases = []
def case(name, fn): cases.append((name, fn))

def refnv(lines):
    lines = [l for l in lines if l and not l.startswith("[probe-v2/check]")
             and l != "[probe-v2/end]"]
    c = [l for l in lines if l != PAGE]
    return "\n".join(lines + [
        f"[probe-v2/check] lines_before={len(c)} fnv1a32=0x{v.fnv1a32(c):x}",
        "[probe-v2/end]"]) + "\n"

S = R / "cont-batch-20261211-1239"
# The shells were the second unpinned direct load in the original test:
# a drifted shell would silently change what 45/45 means. Full pin each.
SHELLS = {
    "qemu_v21": (S / "c-qemu-section.txt",
                 "842a20a4ddf5946c7cb75e01fb43a0645848ff09c0b4a60cf2f6ca63af638ba7", 2971),
    "host_fdt": (S / "c-host-fdt.txt",
                 "475214f60d9247465cda894eb4ec1c35238a1adfa893b607ad3e5c93e46403c7", 8914),
    "qemu_v22": (S / "g-qemu-section.txt",
                 "60e648c6eb1c8df8fdd120ceab56cba0d54f60a96289a62c473278e3a2836b1e", 4546),
    "synth_ufs": (S / "g-synth-ufs.txt",
                  "987110b798b5e22ef29891362cc6f7bae0701f30eb05beb6c9ceba0b4df9c833", 3924),
}
def _shell(name, entry=None):
    path, want, nbytes = entry or SHELLS[name]
    if len(want) != 64:
        raise RuntimeError(f"STOP shell {name} pin is not a full sha256")
    try:
        data = path.read_bytes()
    except OSError:
        raise RuntimeError(f"STOP shell {name} unavailable") from None
    if len(data) != nbytes or hashlib.sha256(data).hexdigest() != want:
        raise RuntimeError(f"STOP shell {name} drifted")
    # Same universal-newline result as the original read_text()
    # (host_fdt carries CRLF); the hash above is over the raw bytes.
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
Q = _shell("qemu_v21").splitlines()      # v2.1 QEMU
H = _shell("host_fdt").splitlines()      # host FDT
U = _shell("qemu_v22")                   # v2.2 UFSGEO
SY = _shell("synth_ufs")
parse = lambda t, m=v: m.Parser(t, {}).parse()

def var_mp():
    out = []
    for l in Q:
        if l == "MP protocol absent":
            out.append("MP GetNumberOfProcessors status=0x0 total=4 enabled=4")
        elif "fb_base" in l: pass
        elif l.startswith("GOP "): out.append("GOP absent")
        elif l.startswith("IMAGE "): out.append("IMAGE absent")
        else: out.append(l)
    return refnv(out)
def var_skip():
    out = [l for l in Q if not l.startswith(("MRS try", "CPU "))]
    out.insert(2, "CPU MRS skipped: not aarch64 build")
    return refnv(out)
def var_magic():
    return refnv(["FDT bad-magic 0x1234" if l == "FDT absent"
                  else l.replace("TABLE FDT absent", "TABLE FDT present")
                  for l in Q])
def var_mapunavail():
    out = []
    for l in Q:
        if l.startswith("M type="): continue
        out.append("[map/end] unavailable" if l.startswith("[map/end]")
                   else "IMAGE absent" if l.startswith("IMAGE ") else l)
    return refnv(out)
def var_host(extra, ext_fix=None):
    out = list(H)
    out[out.index("FDT base unavailable-host")] = "FDT base=0x10000000"
    i = next(j for j, l in enumerate(out) if l.startswith("FDT ext"))
    if ext_fix: out[i] = out[i].replace(*ext_fix)
    out[i:i] = extra
    return refnv(out)
HOST_PLUS = var_host(["FDT memrsv base=0x10000000 size=0x1000",
                      "FDT mem-reg unparsed (cells 3/3)"], ("memrsv=0", "memrsv=1"))
HOST_TRUNC = var_host(["FDT memrsv truncated cap=4",
                       "FDT mem-reg truncated total_entries=9"])
NO_DTB = refnv(["[probe-v2/start] HOST-TEST v2.1", "host: cannot open dtb"])
VARIANTS = [refnv(Q), refnv(H), U, SY, var_mp(), var_skip(), var_magic(),
            var_mapunavail(), HOST_PLUS, HOST_TRUNC, NO_DTB]

def gopx_log(soi=36):
    gx = ["GOPX handles status=0x0 count=1 protocol_ok=1 protocol_fail=0 console_handle_idx=0",
          "GOPX console status=0x0 handle=present gop=present mode=present info=present instance_idx=0 instance_matches=1",
          "GOPX locate status=0x0 gop=present mode=present info=present instance_idx=0 instance_matches=1",
          "GOPX identity same_instance=yes"]
    for r in ("console", "locate"):
        gx.append(f"GOPX {r} mode mode=0 max_mode=1 sizeofinfo={soi} "
                  "fb_base=0x80000000 fb_bytes=256")
        gx.append(f"GOPX {r} info withheld sizeofinfo<36" if soi < 36 else
                  f"GOPX {r} info version=0 8x8 stride_px=8 format=1 "
                  "masks=0x0,0x0,0x0,0x0")
    out, done = [], False
    for l in Q:
        if l.startswith("[probe-v2/start]"):
            out.append("[probe-v2/start] yudi read-only probe "
                       "v2.2-gopx-draft UNAPPROVED (offline draft)")
        elif l.startswith("GOP "):
            if not done: out += gx; done = True
        else: out.append(l)
    return refnv(out)

# ---- USBP synthetic blocks ---------------------------------------------
def reg_block(schema, batch, fields, base, raw=None):
    lines = [f"USBP begin schema={schema} batch={batch} n={len(fields)}"]
    for i, (n, o) in enumerate(fields):
        lines += [f"USBP try {n}", f"USBP reg {n} addr={base + o:#x} "
                  f"raw={(raw or {}).get(n, i):#x}"]
    return lines + [f"USBP end batch={batch} fields={len(fields)}"]
GCC2 = [(n, o) for n, o, _s, _g in u2.gcc_fields2(u1)]
GB, SB = u1.WINDOWS["gcc"][0], u1.WINDOWS["smmu"][0]
GCC = lambda **kw: reg_block(2, "p1a-gcc-merged", GCC2, GB, **kw)
IDR = lambda: reg_block(2, "p1b1-smmu-idr",
                        [(n, o) for n, o, *_ in u1.SMMU_IDR_FIELDS], SB)
def smr(order=(0, 1)):
    lines = [f"USBP begin schema=2 batch=p1b2-smmu-smr n={len(order)}"]
    for i in order:
        lines += [f"USBP try smmu_grp{i}",
                  f"USBP smmu-grp {i} smr={i + 1:#x} s2cr={i + 2:#x}"]
    return lines + [f"USBP end batch=p1b2-smmu-smr fields={len(order)}"]
def vbus(conds=("no-peripheral", "peripheral", "charger"), try_line=None):
    lines = [f"USBP begin schema=2 batch=p0-vbus n={len(conds)}"]
    if try_line: lines.append(try_line)
    lines += [f"USBP vbus cond={c} mv=5000 ma=na online=yes" for c in conds]
    return lines + [f"USBP end batch=p0-vbus fields={len(conds)}"]
def cdb(magic=None, identical=1, hdr_off=0, try_name="cmddb", absent=("SN3",)):
    lines = ["USBP begin schema=2 batch=p1c-cmddb-merged n=12",
             f"USBP try {try_name}",
             f"USBP cdb-head version=0x1 "
             f"magic={(u1.CDB_MAGIC if magic is None else magic):#x} "
             f"fnv1a32=0x2 passes=2 identical={identical}"]
    lines += [f"USBP cdb-rsc {i} slv={i} hdr_off={hdr_off if i == 0 else 0} "
              f"data_off=0 cnt=0 ver=1" for i in range(8)]
    data = 9
    for name in u2.CDB_NAMES2:
        if name in absent:
            lines.append(f"USBP cdb-absent {name}"); data += 1; continue
        slave, ln = (3, 4) if name in ("QUP1", "SN3") else (5, 8)
        lines.append(f"USBP cdb-ent {name} slave={slave} addr={slave << 16:#x} "
                     f"len={ln} aux_words={ln // 4} trunc=0")
        lines += [f"USBP cdb-aux {name} {i} 0x{i:x}" for i in range(ln // 4)]
        data += 1 + ln // 4
    return lines + [f"USBP end batch=p1c-cmddb-merged fields={data}"]
CDB_ERR = ["USBP begin schema=2 batch=p1c-cmddb-merged n=12", "USBP try cmddb",
           "USBP cdb-error bounds", "USBP end batch=p1c-cmddb-merged fields=1"]
ALL = lambda: [vbus(), GCC(), IDR(), smr(), cdb()]
ev = lambda blocks, text=U, **kw: J.evaluate(text, blocks, **kw)
has = lambda d, s: any(s in e for e in d["errors"] + d["incomplete"])

# ---- coverage -----------------------------------------------------------
def cov_v22():
    seen = {k for t in VARIANTS for l in t.splitlines()
            for k, p in v.P.items() if p.match(l)}
    return seen == set(v.P) and len(v.P) == 66
case("C01 unified v2.2: all 66 line types in synthetic/in-case samples", cov_v22)
case("C02 in-case shells alone cover only 54/66 (12 needed variants)",
     lambda: len({k for t in VARIANTS[:4] for l in t.splitlines()
                  for k, p in v.P.items() if p.match(l)}) == 54)
case("C03 mp/gop-absent/image-absent, mrs-skip, map-unavailable valid",
     lambda: all(parse(t)["valid"] for t in
                 (var_mp(), var_skip(), var_mapunavail(), HOST_PLUS)))
case("C04 HOLE bad-magic FDT parses valid (faithful, not usable)",
     lambda: parse(var_magic())["valid"]
     and parse(var_magic())["fdt"]["bad_magic"] == 0x1234)
case("C05 truncated memrsv/mem-reg and host-no-dtb hard-refused",
     lambda: not parse(HOST_TRUNC)["valid"] and not parse(NO_DTB)["valid"])
def cov_usbp():
    lines = [l for b in ALL() + [CDB_ERR] for l in b]
    seen = {k for l in lines for k, p in u1.P.items() if p.match(l)}
    return seen == set(u1.P) and len(u1.P) == 12
case("C06 USBP: all 12 line types across 5 batches + cdb-error", cov_usbp)
def cov_gopx():
    ts = [gopx_log(), gopx_log(35)]
    seen = {k for t in ts for l in t.splitlines()
            for k, p in g.P.items() if k.startswith("gopx") and p.match(l)}
    return len(seen) == 7 and all(parse(t, g)["valid"] for t in ts)
case("C07 GOPX draft: all 7 line types valid in its own parser", cov_gopx)

# ---- version / family collisions ---------------------------------------
case("X01 two v2.2s: GOPX log classified 2.2 by unified, then refused",
     lambda: (lambda d: d["probe_version"] == "2.2" and not d["valid"]
              and any("UFSGEO" in e for e in d["errors"]))(parse(gopx_log())))
case("X02 UFSGEO v2.2 log classified version 2 by GOPX parser, refused",
     lambda: parse(U, g)["probe_version"] == "2" and not parse(U, g)["valid"])
case("X03 line families disjoint: unified-only 8 UFSGEO, GOPX-only 7",
     lambda: len(set(v.P) - set(g.P)) == 8 and len(set(g.P) - set(v.P)) == 7)
case("X04 schema names collide too: unified /1 at v2.2, GOPX /2-draft",
     lambda: parse(U)["schema"].endswith("/1")
     and parse(gopx_log(), g)["schema"].endswith("/2-draft"))
case("X05 HOLE USBP after [probe-v2/end] valid+vanishes in unified alone",
     lambda: parse(U + "\n".join(GCC()) + "\n")["valid"])
case("X06 gate refuses foreign lines anywhere in probe text",
     lambda: ev(ALL(), U + "\n".join(GCC()))["joint_status"] == "REFUSED"
     and ev(ALL(), gopx_log())["joint_status"] == "REFUSED")
case("X07 inventory batch_order names != item batch names (2 suffixes)",
     lambda: len([b for b in inv["batch_order"]
                  if b not in {i["batch"] for i in inv["items"]}
                  and b != "offline N"]) == 2)
case("X08 76 inventory is keyboard/USB only: 0 probe/UFSGEO/GOPX items",
     lambda: not any(k in json.dumps(i) for i in inv["items"]
                     for k in ("UFSGEO", "GOPX", "BLOCKIO", "MRS")))

# ---- inventory x parser tables -----------------------------------------
def tables():
    items = {i["id"]: i for i in inv["items"]}
    gcc = [i["id"] for i in inv["items"] if i["batch"] == "p1a-gcc-merged"]
    return (gcc == [n for n, _ in GCC2]
            and all(items[n]["addr"] == GB + o for n, o in GCC2)
            and all(items[n]["addr"] == SB + o
                    for n, o, *_ in u1.SMMU_IDR_FIELDS)
            and [f"cmddb_{n}" for n in u2.CDB_NAMES2]
                == [i["id"] for i in inv["items"]
                    if i["batch"] == "p1c-cmddb-merged"][2:])
case("T01 GCC34/IDR2 id+order+addr and CMD DB 12 names match inventory", tables)
case("T02 stale text: inventory still says schema must be bumped 28->34",
     lambda: any("schema须升版" in i["parser"] for i in inv["items"]))
case("T03 no parser: KBP 4 + KB write 3; blocked 14 with parser NONE",
     lambda: [sum(i["batch"] == b for i in inv["items"])
              for b in ("k1b-se13-geni", "w-kb-rom", "NO-BATCH-BLOCKED")]
     == [4, 3, 14])
case("T04 one smmu-grp line = 2 items; cmddb_rsc_8 = 8 lines, 1 item",
     lambda: ev(ALL())["ledger"]["smmu_smr_n"]["status"] == "collected"
     and ev(ALL())["ledger"]["smmu_s2cr_n"]["status"] == "collected"
     and len(ev(ALL())["ledger"]["cmddb_rsc_8"]["value"]) == 8)

# ---- joint good / missing ledger ---------------------------------------
def good():
    d = ev(ALL())
    return (d["joint_status"] == "PARSED_UNBOUND" and not d["errors"]
            and d["counts"] == {"collected": 54, "absent_recorded": 1,
                                "no_parser": 7, "blocked_no_row_type": 14})
case("J01 all 5 batches+probe: 54 collected/1 absent/7 no-parser/14 blocked",
     good)
case("J02 clean parse is never evidence: unbound+no-checksum residuals",
     lambda: any("run binding" in r for r in ev(ALL())["residuals"])
     and any("no checksum" in r for r in ev(ALL())["residuals"]))
case("J03 nothing supplied: 55 missing, every value the string missing",
     lambda: (lambda d: d["counts"]["missing"] == 55
              and all(e["value"] == "missing" for e in d["ledger"].values())
              and d["joint_status"] == "INCOMPLETE")(J.evaluate()))
case("J04 absent (SN3) distinct from missing; no null values anywhere",
     lambda: ev(ALL())["ledger"]["cmddb_SN3"]["status"] == "absent_recorded"
     and all(e["value"] is not None for e in ev(ALL())["ledger"].values()))
case("J05 HOLE schema 2 vbus ma=na becomes None, not missing",
     lambda: u2.parse_block(vbus())["records"]["obs"][0]["ma"] is None)
case("J06 probe evidence missing fields carried through as strings",
     lambda: "F6_abl_load_range" in ev(ALL())["probe"]["evidence_missing"])
def hung():
    lines = GCC(); i = lines.index("USBP try se13_rcg_cmd")
    d = ev([vbus(), lines[:i + 1], IDR(), smr(), cdb()])
    return (d["joint_status"] == "INCOMPLETE"
            and d["ledger"]["se13_rcg_cmd"]["status"] == "missing"
            and "hung at" in d["ledger"]["se13_rcg_cmd"]["reason"]
            and d["ledger"]["gdscr"]["status"] == "collected")
case("J07 hang: partial kept, unread fields missing+hung_at, not guessed", hung)

# ---- holes the family parsers accept, gate must catch ------------------
case("H01 HOLE 1 vbus line / 3x charger complete in schema 2",
     lambda: u2.parse_block(vbus(("charger",)))["complete"]
     and u2.parse_block(vbus(("charger",) * 3))["complete"])
case("H02 gate: vbus condition coverage incomplete, items missing",
     lambda: (lambda d: d["joint_status"] == "INCOMPLETE"
              and d["ledger"]["usb_vbus_peripheral"]["status"] == "missing")(
         ev([vbus(("charger",) * 3), GCC(), IDR(), smr(), cdb()])))
case("H03 HOLE cdb identical=0 and bad magic complete in schema 2",
     lambda: u2.parse_block(cdb(identical=0))["complete"]
     and u2.parse_block(cdb(magic=0x1234))["complete"])
case("H04 gate hard-refuses non-identical snapshot and bad magic",
     lambda: ev([vbus(), GCC(), IDR(), smr(), cdb(identical=0)])["joint_status"]
     == "REFUSED"
     and ev([vbus(), GCC(), IDR(), smr(), cdb(magic=0x1234)])["joint_status"]
     == "REFUSED")
case("H05 HOLE rsc hdr_off leaving region anomaly-only; gate refuses",
     lambda: u2.parse_block(cdb(hdr_off=0x40000))["complete"]
     and ev([vbus(), GCC(), IDR(), smr(),
             cdb(hdr_off=0x40000)])["joint_status"] == "REFUSED")
def err_partial():
    b = cdb(); b.insert(-1, "USBP cdb-error bounds")
    b[-1] = f"USBP end batch=p1c-cmddb-merged fields={int(b[-1].rsplit('=', 1)[1]) + 1}"
    return b
case("H06 HOLE cdb-error+full partial complete in schema 2; gate refuses",
     lambda: u2.parse_block(err_partial())["complete"]
     and ev([vbus(), GCC(), IDR(), smr(), err_partial()])["joint_status"]
     == "REFUSED")
case("H07 clean cdb-error: schema2 complete, gate incomplete+14 missing",
     lambda: u2.parse_block(CDB_ERR)["complete"] and (lambda d:
         d["joint_status"] == "INCOMPLETE" and d["counts"]["missing"] == 14)(
         ev([vbus(), GCC(), IDR(), smr(), CDB_ERR])))
case("H08 HOLE reversed SMMU groups complete; gate refuses order",
     lambda: u2.parse_block(smr((1, 0)))["complete"]
     and ev([vbus(), GCC(), IDR(), smr((1, 0)), cdb()])["joint_status"]
     == "REFUSED")
case("H09 p1b2 without p1b1 dependency incomplete, N provenance missing",
     lambda: (lambda d: has(d, "without p1b1")
              and any("N provenance" in r for r in d["residuals"]))(
         ev([vbus(), GCC(), smr(), cdb()])))
case("H10 HOLE any try name before cdb-head; try line in vbus swallowed",
     lambda: u2.parse_block(cdb(try_name="anything"))["complete"]
     and u2.parse_block(vbus(try_line="USBP try whatever"))["complete"])
case("H11 gate refuses both try-line abuses",
     lambda: ev([vbus(), GCC(), IDR(), smr(),
                 cdb(try_name="anything")])["joint_status"] == "REFUSED"
     and ev([vbus(try_line="USBP try whatever"), GCC(), IDR(), smr(),
             cdb()])["joint_status"] == "REFUSED")
case("H12 HOLE flipped USBP raw= undetectable (no checksum), residual kept",
     lambda: ev([vbus(), GCC(raw={"gdscr": 0xdead}), IDR(), smr(),
                 cdb()])["joint_status"] == "PARSED_UNBOUND")

def cdb_data_off():
    return [l.replace("data_off=0", "data_off=999999", 1)
            if l.startswith("USBP cdb-rsc 0 ") else l for l in cdb()]
case("H13 HOLE rsc data_off never checked in schema 2; gate refuses",
     lambda: u2.parse_block(cdb_data_off())["complete"]
     and ev([vbus(), GCC(), IDR(), smr(), cdb_data_off()])["joint_status"]
     == "REFUSED")

# ---- hard refusals ------------------------------------------------------
case("R01 schema-1 GCC 28 refused in joint gate, not up-converted",
     lambda: ev([reg_block(1, "p1a-gcc", [(n, o) for n, o, *_ in u1.GCC_FIELDS],
                           GB)])["joint_status"] == "REFUSED")
case("R02 KBP/GENI, KB write and blocked batches have no row type",
     lambda: all(ev([[f"USBP begin schema=2 batch={b} n=1"]])["joint_status"]
                 == "REFUSED" for b in ("k1b-se13-geni", "w-kb-rom",
                                        "NO-BATCH-BLOCKED", "kbp")))
case("R03 duplicate batch refused (two snapshots)",
     lambda: ev(ALL() + [GCC()])["joint_status"] == "REFUSED")
case("R04 unknown USBP line / wrong addr / missing field refused",
     lambda: ev([GCC()[:3] + ["USBP frobnicate x"] + GCC()[3:]])["joint_status"]
     == "REFUSED"
     and ev([reg_block(2, "p1a-gcc-merged",
                       [(n, o + 4 if n == "gdscr" else o) for n, o in GCC2],
                       GB)])["joint_status"] == "REFUSED")
case("R05 probe FNV mismatch and truncated section refused",
     lambda: ev(ALL(), U.replace("count=4", "count=5", 1))["joint_status"]
     == "REFUSED" and ev(ALL(), U[:400])["joint_status"] == "REFUSED")
case("R06 pinned files hash-clean; gate replaces nothing",
     lambda: J._load()[1] is None and J.APPROVAL_STATUS.endswith("NOT_IN_USE"))

# ---- GOPX pin repair (P01-P12); mutants are temp copies only -------------
def _mutant(name, mutate=lambda d: d[:-1] + bytes([d[-1] ^ 1])):
    td = tempfile.TemporaryDirectory()
    path, want, n = J.PINNED[name]
    tmp = Path(td.name) / path.name
    tmp.write_bytes(mutate(path.read_bytes()))
    pinned = dict(J.PINNED); pinned[name] = (tmp, want, n)
    return td, pinned
def _stop(name, mutate=lambda d: d[:-1] + bytes([d[-1] ^ 1])):
    td, pinned = _mutant(name, mutate)
    with td:
        return J._load(pinned)[1]
case("P01 5 pins incl GOPX: full 64-hex sha256 + bytes, all match disk",
     lambda: len(J.PINNED) == 5 and "gopx" in J.PINNED
     and J.PINNED["gopx"][1] ==
     "12dcb24bc15b2afd5bfddc351cfbd3c00085094e5eb0985399429e2d3feca647"
     and J.PINNED["gopx"][2] == 43334
     and all(len(w) == 64 and set(w) <= set("0123456789abcdef")
             and len(p.read_bytes()) == n
             and hashlib.sha256(p.read_bytes()).hexdigest() == w
             for p, w, n in J.PINNED.values()))
def _no_direct():
    src = Path(__file__).read_text()
    return (g is mods["gopx"] and ("spec_from_" + "file_location") not in src
            and ("import" + "lib") not in src)
case("P02 GOPX comes from pinned table; no bare-path loader in test",
     _no_direct)
case("P03 GOPX same-length 1-byte drift STOPs, named",
     lambda: _stop("gopx") == "STOP pinned gopx drifted")
case("P04 GOPX appended byte and truncated copy both STOP",
     lambda: _stop("gopx", lambda d: d + b"\n") == "STOP pinned gopx drifted"
     and _stop("gopx", lambda d: d[:-1]) == "STOP pinned gopx drifted")
def _missing():
    pinned = dict(J.PINNED)
    pinned["gopx"] = (Path(tempfile.gettempdir()) / "yudi-gopx-absent.py",
                      J.PINNED["gopx"][1], J.PINNED["gopx"][2])
    return J._load(pinned)[1] == "STOP pinned gopx unavailable"
case("P05 missing GOPX STOPs unavailable, not skipped", _missing)
case("P06 every one of the 5 pins drift-STOPs by name",
     lambda: all(_stop(n) == f"STOP pinned {n} drifted" for n in J.PINNED))
def _short():
    pinned = dict(J.PINNED)
    p, w, n = pinned["gopx"]; pinned["gopx"] = (p, w[:8], n)
    return J._load(pinned)[1] == "STOP pinned gopx pin is not a full sha256"
case("P07 8-hex short pin (1439 DESIGN style) refused outright", _short)
def _eval_stop():
    td, pinned = _mutant("gopx")
    with td:
        old = J.PINNED; J.PINNED = pinned
        try:
            d = J.evaluate(U, ALL())
        finally:
            J.PINNED = old
    return (d["joint_status"] == "STOP" and d["ledger"] == {}
            and d["errors"] == ["STOP pinned gopx drifted"])
case("P08 evaluate() on drifted GOPX: STOP, empty ledger, no parse",
     _eval_stop)
def _read_once():
    counts, orig = {}, Path.read_bytes
    def counting(self):
        counts[str(self)] = counts.get(str(self), 0) + 1
        return orig(self)
    Path.read_bytes = counting
    try:
        m, e = J._load()
    finally:
        Path.read_bytes = orig
    return e is None and len(m) == 5 and all(
        counts.get(str(p)) == 1 for p, _w, _n in J.PINNED.values())
case("P09 gate reads each pinned file exactly once, execs verified bytes",
     _read_once)
def _triple():
    a, b, c = parse(refnv(Q)), parse(refnv(Q), g), parse(gopx_log(), g)
    return (a["schema"] == b["schema"] == "yudi-probe-v2-parsed/1"
            and a["probe_version"] == b["probe_version"] == "2.1"
            and J.PINNED["unified_v22"][1] != J.PINNED["gopx"][1]
            and c["probe_version"] == "2.2-gopx-draft"
            and c["schema"].endswith("/2-draft"))
case("P10 schema alone cannot split the v2.2s; hash+version+schema can",
     _triple)
case("P11 4 in-case shells full-pinned (2nd unpinned load, now closed)",
     lambda: len(SHELLS) == 4 and all(
         len(w) == 64 and len(p.read_bytes()) == n
         and hashlib.sha256(p.read_bytes()).hexdigest() == w
         for p, w, n in SHELLS.values()))
def _shell_stop():
    out = []
    with tempfile.TemporaryDirectory() as td:
        p, w, n = SHELLS["qemu_v22"]
        tmp = Path(td) / p.name
        d = p.read_bytes(); tmp.write_bytes(d[:-1] + bytes([d[-1] ^ 1]))
        for entry in ((tmp, w, n), (Path(td) / "absent.txt", w, n),
                      (p, w[:8], n)):
            try:
                _shell("qemu_v22", entry); out.append("no-stop")
            except RuntimeError as e:
                out.append(str(e))
    return out == ["STOP shell qemu_v22 drifted",
                   "STOP shell qemu_v22 unavailable",
                   "STOP shell qemu_v22 pin is not a full sha256"]
case("P12 shell drift / missing / short pin all STOP", _shell_stop)

fails = []
for name, fn in cases:
    try:
        ok = bool(fn())
    except Exception as e:  # noqa: BLE001
        ok, name = False, f"{name} [{type(e).__name__}: {e}]"
    print(("PASS" if ok else "FAIL"), name)
    if not ok: fails.append(name)
print(f"\nran={len(cases)} passed={len(cases) - len(fails)} "
      f"first_error={fails[0] if fails else 'none'}")
sys.exit(1 if fails else 0)
