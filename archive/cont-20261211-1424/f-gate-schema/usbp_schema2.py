#!/usr/bin/env python3
"""UNAPPROVED offline DRAFT: USBP schema 2 (merged GCC 34 / CMD DB 12).

DESIGN ONLY, default NOT compiled into any probe, replaces nothing in use:
probe v2.1 and usb-probe-20261211-batch2e/usb_probe_design.py (schema 1)
are untouched, and schema-1 blocks here are delegated to that hash-pinned
file so old samples cannot regress by reimplementation. No MMIO/I2C/SPMI
access, no write path, no device value: a table and a host parser for lines
a future separately-approved probe would emit. Per c-probe-merged, the new
schema and the probe emitting it must be adopted in the same approval batch.

What changes, and only this (c-probe-merged C2/C4):
* p1a-gcc (n=28) -> p1a-gcc-merged (n=34): the 28 USB GCC fields in their
  schema-1 order (GDSCR first), qup_vote renamed qup_vote_shared (same
  register, one read, shared snapshot), then the 6 SE13 GCC fields.
  SE13 DFSR is in (DFS part, offset in-case); no SE5 DFSR field exists and
  none is derived by translation.
* p1c-cmddb (n=10) -> p1c-cmddb-merged (n=12): QUP1 inserted after the
  four rails, SN3 appended; SN2/SN0/SH0/MC0/ACV deduplicated, one
  two-pass snapshot. QUP1/SN3 get NO slave/length expectation (not
  in-case); SN3 is collect-only falsification, so absent is normal and
  present is an anomaly, never a requirement.
* p0-vbus / p1b1-smmu-idr / p1b2-smmu-smr tables and line grammar are
  schema-1 verbatim. k1b-se13-geni, KBP line types and every write or
  side-effect batch are NOT added here -- they have no row type in schema 2
  either, so they cannot be smuggled in by the version bump.

Compatibility is exact dispatch on (schema, batch), never aliasing:
schema 1 keeps old names/tables via the frozen parser; schema 2 refuses
old batch names, old field name qup_vote, and old counts. Records are not
up-converted: a 28-field sample is missing SE13 because it was not
collected, and comparison layers must say so (NAME_MAP_1_TO_2 documents
the one rename without rewriting evidence).
"""
import hashlib
import importlib.util
from pathlib import Path

APPROVAL_STATUS = "UNAPPROVED_DRAFT_NOT_IN_USE"
SCHEMA2 = 2
V1 = (Path(__file__).parents[2] / "usb-probe-20261211-batch2e"
      / "usb_probe_design.py")
V1_SHA256 = ("9da2214071a211e734cfbac11d2bef70c2abbee5d11dd212bd528474"
             "ca348db6")
NAME_MAP_1_TO_2 = {"qup_vote": "qup_vote_shared"}   # same addr, one read

# SE13 GCC fields from c-probe-merged inventory (keyboard-se13: stock clock
# IDs = public gcc-sm8450 table, not device-measured). No gate number is
# invented for them.
SE13_FIELDS = [
    ("se13_branch_cbcr", 0x28610, "keyboard-se13", None),
    ("se13_rcg_cmd",     0x28618, "keyboard-se13", None),
    ("se13_rcg_cfg",     0x2861C, "keyboard-se13", None),
    ("se13_rcg_dfsr",    0x2862C, "keyboard-se13", None),
    ("se13_m_ahb_cbcr",  0x28004, "keyboard-se13", None),
    ("se13_s_ahb_cbcr",  0x28008, "keyboard-se13", None),
]
CDB_NAMES2 = ["ldob5", "ldoc10", "smpb10", "ldob2", "QUP1",
              "SN2", "SN0", "SH0", "MC0", "ACV", "CN0", "SN3"]
CDB_BCM_EXPECTED = {"SN2", "SN0", "SH0", "MC0", "ACV", "CN0"}  # schema-1 set
BATCHES2 = ("p0-vbus", "p1a-gcc-merged", "p1b1-smmu-idr",
            "p1b2-smmu-smr", "p1c-cmddb-merged")


def _load_v1():
    try:
        if hashlib.sha256(V1.read_bytes()).hexdigest() != V1_SHA256:
            return None
        spec = importlib.util.spec_from_file_location("pinned_usbp_v1", V1)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def gcc_fields2(v1):
    old = [(NAME_MAP_1_TO_2.get(n, n), o, s, g)
           for n, o, s, g, _a in v1.GCC_FIELDS]
    return old + SE13_FIELDS


def validate_design2():
    """Table self-checks; empty list = ok."""
    v1 = _load_v1()
    if v1 is None:
        return ["pinned schema-1 file unavailable or drifted"]
    e, f = [], gcc_fields2(v1)
    if len(f) != 34 or len(CDB_NAMES2) != 12:
        e.append("counts are not 34/12")
    if len({x[0] for x in f}) != 34 or len({x[1] for x in f}) != 34:
        e.append("duplicate GCC name/offset (shared vote read twice?)")
    _b, size, _s = v1.WINDOWS["gcc"]
    for n, o, _s2, _g in f:
        if o % 4 or o < 0 or o + 4 > size or o in v1.EXCLUDED_GCC:
            e.append(f"{n} {o:#x} unaligned/outside/excluded")
    if f[0][0] != "gdscr":
        e.append("GDSCR must stay first")
    if any("se5" in n and "dfsr" in n for n, *_ in f):
        e.append("SE5 DFSR must not exist")
    if [x[1] for x in f[:28]] != [x[1] for x in v1.GCC_FIELDS]:
        e.append("first 28 offsets/order drifted from schema 1")
    if [n for n in CDB_NAMES2 if n in v1.CDB_NAMES] != v1.CDB_NAMES:
        e.append("old CMD DB names lost or reordered")
    if any(len(n) > 8 for n in CDB_NAMES2):
        e.append("CMD DB name longer than the 8-byte id")
    return e


def parse_block(lines):
    """Dispatch exactly on schema; 1 -> frozen parser, 2 -> below."""
    v1 = _load_v1()
    base = {"schema": None, "batch": None, "records": {}, "anomalies": [],
            "errors": [], "complete": False, "hung_at": None,
            "approval_status": APPROVAL_STATUS}
    if v1 is None:
        base["errors"].append("STOP pinned schema-1 file unavailable/drifted")
        return base
    rows = [l for l in lines if l != v1.PAGE and l != ""]
    m = v1.P["begin"].match(rows[0]) if rows else None
    if not m:
        base["errors"].append("first line is not USBP begin")
        return base
    schema = int(m.group(1))
    if schema == 1:
        d = v1.parse_usb_block(lines)      # frozen, byte-for-byte behaviour
        d["approval_status"] = APPROVAL_STATUS
        return d
    if schema != SCHEMA2:
        base["errors"].append(f"schema {schema} not in (1, 2)")
        return base
    return _parse2(v1, rows, m, base)


def _parse2(v1, rows, m, d):
    batch, n = m.group(2), int(m.group(3))
    d.update(schema="yudi-usb-probe/2", batch=batch, n=n)
    err, anom = d["errors"].append, d["anomalies"].append
    if batch not in BATCHES2:
        err(f"unknown schema-2 batch {batch!r} (old names, GENI/KBP and "
            "write batches have no schema-2 row type)")
        return d
    reg = {"p1a-gcc-merged": ("gcc", gcc_fields2(v1)),
           "p1b1-smmu-idr": ("smmu", [(a, o, s, g) for a, o, s, g, _x
                                      in v1.SMMU_IDR_FIELDS])}
    if batch in reg and n != len(reg[batch][1]):
        err(f"n={n} but {batch} table has {len(reg[batch][1])}")
    if batch == "p1b2-smmu-smr" and not 1 <= n <= v1.SMMU_N_CAP:
        err(f"smmu n={n} outside 1..{v1.SMMU_N_CAP}")
    if batch == "p0-vbus" and not 1 <= n <= v1.VBUS_N_CAP:
        err(f"vbus n={n} outside 1..{v1.VBUS_N_CAP}")
    if batch == "p1c-cmddb-merged" and n != len(CDB_NAMES2):
        err(f"cmddb n={n} != {len(CDB_NAMES2)} names")

    body, end = rows[1:], None
    if body and v1.P["end"].match(body[-1]):
        end, body = v1.P["end"].match(body[-1]), body[:-1]
    pending, data = None, 0
    for line in body:
        hit = [(k, p.match(line)) for k, p in v1.P.items() if p.match(line)]
        if len(hit) != 1:
            err(f"malformed/ambiguous line: {line!r}"); continue
        k, g = hit[0][0], hit[0][1].groups()
        if k == "try":
            if pending: err(f"try {g[0]} while {pending} unanswered")
            pending = g[0]; continue
        if k in ("begin", "end"):
            err(f"{k} line inside block"); continue
        data += 1
        if k == "reg":
            name, addr, raw = g[0], int(g[1], 16), int(g[2], 16)
            if pending != name: err(f"reg {name} without its try-line")
            pending = None
            if batch not in reg: err(f"reg line in {batch}"); continue
            win, fields = reg[batch]
            tab = {f[0]: f for f in fields}
            if name not in tab: err(f"field {name} not in {batch} table"); continue
            if name in d["records"]: err(f"duplicate field {name}"); continue
            want = v1.WINDOWS[win][0] + tab[name][1]
            if addr != want: err(f"{name} addr {addr:#x} != table {want:#x}")
            d["records"][name] = {"addr": addr, "raw": raw,
                                  "source": tab[name][2], "gate": tab[name][3]}
        elif k == "grp":
            i = int(g[0])
            if pending != f"smmu_grp{i}": err(f"grp {i} without its try-line")
            pending = None
            if batch != "p1b2-smmu-smr": err(f"grp line in {batch}"); continue
            if not 0 <= i < n: err(f"grp {i} outside n={n}"); continue
            if i in d["records"]: err(f"duplicate grp {i}"); continue
            d["records"][i] = {"smr": int(g[1], 16), "s2cr": int(g[2], 16)}
        elif k == "vbus":
            pending = None
            if batch != "p0-vbus": err(f"vbus line in {batch}"); continue
            cond, mv = g[0], int(g[1])
            if cond not in v1.VBUS_CONDS: err(f"vbus cond {cond!r}"); continue
            if mv > 30000: err(f"vbus mv={mv} implausible transcription"); continue
            d["records"].setdefault("obs", []).append(
                {"cond": cond, "mv": mv,
                 "ma": None if g[2] == "na" else int(g[2]), "online": g[3]})
            if cond == "peripheral" and mv < 4000:
                anom(f"peripheral attached but VBUS {mv} mV: gate 5 stays shut")
        elif k.startswith("cdb_"):
            if batch != "p1c-cmddb-merged":
                err(f"{k} line in {batch}"); continue
            _cdb2(v1, d, k, g, err, anom)
            if k in ("cdb_head", "cdb_error"): pending = None
    d["hung_at"] = pending
    if end is None:
        err("no USBP end line" + (f"; stopped at try {pending}" if pending else ""))
        return d
    if end.group(1) != batch: err("end batch mismatch")
    if int(end.group(2)) != data:
        err(f"end fields={end.group(2)} but {data} data lines")
    if pending: err(f"end reached with try {pending} unanswered")
    r = d["records"]
    if batch in reg:
        want = [f[0] for f in reg[batch][1]]
        if list(r) != want:
            err(f"field set/order != table (got {len(r)}/{len(want)})")
        elif batch == "p1a-gcc-merged":
            if r["gpll0_alpha"]["raw"] >> 16:
                anom("GPLL0 alpha high bits set: decode2 refuses a rate")
            if r["gdscr"]["raw"] & 0x6:
                anom("GDSCR HW-control/override set: 1309 piece refuses")
    elif batch == "p1b2-smmu-smr" and sorted(r) != list(range(n)):
        err(f"groups != 0..{n-1}")
    elif batch == "p0-vbus" and len(r.get("obs", [])) != n:
        err("vbus observations != n")
    elif batch == "p1c-cmddb-merged" and "error" not in r:
        if "head" not in r or sorted(r.get("rsc", {})) != list(range(v1.CDB_RSC)):
            err("cmddb head/8 rsc headers incomplete")
        if list(r.get("ent", {})) != CDB_NAMES2:
            err("cmddb names set/order != requested")
        for name, ent in r.get("ent", {}).items():
            if ent and sorted(ent["aux"]) != list(range(ent["aux_words"])):
                err(f"{name} aux words incomplete")
    d["complete"] = not d["errors"]
    return d


def _cdb2(v1, d, k, g, err, anom):
    r = d["records"]
    if k == "cdb_head":
        if "head" in r: err("duplicate cdb-head"); return
        r["head"] = {"version": int(g[0], 16), "magic": int(g[1], 16),
                     "fnv1a32": int(g[2], 16), "passes": int(g[3]),
                     "identical": int(g[4])}
        if r["head"]["magic"] != v1.CDB_MAGIC: anom("CMD DB magic mismatch")
        if r["head"]["passes"] != 2 or not r["head"]["identical"]:
            anom("two passes not identical: snapshot must be discarded")
    elif k == "cdb_rsc":
        i = int(g[0])
        if not 0 <= i < v1.CDB_RSC: err(f"cdb-rsc {i} out of range"); return
        rsc = r.setdefault("rsc", {})
        if i in rsc: err(f"duplicate cdb-rsc {i}"); return
        rsc[i] = dict(zip(("slv", "hdr_off", "data_off", "cnt", "ver"),
                          map(int, g[1:])))
        if v1.CDB_HDR + rsc[i]["hdr_off"] > v1.WINDOWS["cmddb"][1]:
            anom(f"rsc {i} hdr_off leaves the region")
    elif k in ("cdb_ent", "cdb_absent"):
        name = g[0]
        if name not in CDB_NAMES2: err(f"cdb name {name} not requested"); return
        ent = r.setdefault("ent", {})
        if name in ent: err(f"duplicate cdb name {name}"); return
        if k == "cdb_absent":
            ent[name] = None
            if name != "SN3":            # SN3 absent is the expected shape
                anom(f"{name} absent from CMD DB")
            return
        slave, addr, ln, words, trunc = (int(g[1]), int(g[2], 16),
                                         int(g[3]), int(g[4]), int(g[5]))
        if words > v1.CDB_AUX_WORDS_CAP or \
                words != min(-(-ln // 4), v1.CDB_AUX_WORDS_CAP):
            err(f"{name} aux_words={words} inconsistent with len={ln}")
        if bool(trunc) != (ln > 4 * v1.CDB_AUX_WORDS_CAP):
            err(f"{name} trunc flag inconsistent with len={ln}")
        ent[name] = {"slave": slave, "addr": addr, "len": ln,
                     "aux_words": words, "trunc": trunc, "aux": {}}
        if addr == 0: anom(f"{name} addr 0")
        if ((addr >> 16) & 7) != slave: anom(f"{name} addr slave bits != slave")
        if name in CDB_BCM_EXPECTED and (slave != 5 or ln < 8):
            anom(f"{name} expected BCM slave 5 aux>=8, got {slave}/{ln}")
        if name == "SN3":
            anom("SN3 present: collect-only falsification, never required "
                 "or planned (A1 ruling)")
    elif k == "cdb_aux":
        name, i = g[0], int(g[1])
        ent = r.get("ent", {}).get(name)
        if not ent: err(f"cdb-aux for unknown/absent {name}"); return
        if not 0 <= i < ent["aux_words"]: err(f"{name} aux {i} out of range"); return
        if i in ent["aux"]: err(f"duplicate {name} aux {i}"); return
        ent["aux"][i] = int(g[2], 16)
    elif k == "cdb_error":
        r["error"] = g[0]; anom(f"on-device extraction stopped: {g[0]}")
