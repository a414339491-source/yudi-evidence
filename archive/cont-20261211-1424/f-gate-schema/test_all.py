#!/usr/bin/env python3
"""Synthetic tests only: fixture addresses/sizes/hashes/raw values, no yudi
value, no device. Imports v1 gate, carve gate and schema-1 parser read-only."""
import copy
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "b-panic-pool"))
sys.path.insert(0, str(HERE.parents[1] / "cont-20261211-1419" / "f-panic-gate"))
sys.path.insert(0, str(HERE.parents[1] / "usb-probe-20261211-batch2e"))
import panic_gate as v1gate
import panic_gate_v2 as g2
import pool_carve_gate as pg
import usb_probe_design as u1
import usbp_schema2 as u2

H, B = "ab" * 32, "synthetic-binding-1"
POOL_B, POOL_N, HOLE_N = 1 << 24, 1 << 22, 1 << 20
HOLE_B, CHOSEN, HEADER = POOL_B + (1 << 20), 1 << 18, 4096
cases = []
def case(name, fn): cases.append((name, fn))

# ---------- panic gate v2 fixtures ----------
def consumer(b=B, h=H):
    return {"binding_id": b, "node_name": "pram", "placement_closed": True,
            "header": {"status": "CLOSED", "size_bytes": HEADER,
                       "evidence_sha256": h},
            "paddr": {"status": "CLOSED", "defined_for_target": False,
                      "evidence_sha256": H}}

def carve(origin="firmware_explicit_for_xnu", kind="inherited_uefi_pool",
          route="exclusion_list_consumed", b=B):
    ev = {"binding_id": b, **{n: {"level": "proven", "sha256": H,
                                  "binding_id": b}
                              for n in pg.COMMON_EVIDENCE
                              + (pg.ROUTE_EVIDENCE[route],)}}
    prot = {"binding_id": b, **{n: [] for n in pg.PROTECTED_NAMES}}
    prot["ramoops"] = [{"base": POOL_B, "length": 1 << 19}]
    return {"synthetic": True, "binding_id": b, "alignment_bytes": 1 << 12,
            "min_pool_remainder_bytes": 1 << 20,
            "pool": {"binding_id": b, "pool_kind": kind,
                     "base": POOL_B, "length": POOL_N},
            "hole": {"binding_id": b, "base": HOLE_B, "length": HOLE_N,
                     "chosen_size": CHOSEN, "origin": origin,
                     "reused_ramoops": False, "exclusive_owner": "XNU",
                     "other_owners": [], "exclusivity_route": route},
            "protected": prot, "consumer": consumer(b), "evidence": ev}

def bundle2(c=None, origin=None):
    c = c if c is not None else carve()
    x = pg.evaluate(c)
    return {"synthetic": True, "gate_version": 2, "binding_id": B,
            "consumer": consumer(),
            "region": {"binding_id": B, "base": HOLE_B, "reg_length": HOLE_N,
                       "chosen_size": CHOSEN,
                       "evidence_level": "proven_ownership",
                       "origin": origin or c["hole"]["origin"],
                       "reused_ramoops": False, "exclusive_owner": "XNU",
                       "other_owners": [],
                       "runtime_placement_confirmed": True,
                       "evidence_sha256": H},
            "encoding": {"binding_id": B, "provenance": "xnu_2x64le",
                         "reg_hex": struct.pack("<QQ", HOLE_B, HOLE_N).hex(),
                         "chosen_hex": struct.pack("<I", CHOSEN).hex()},
            "readback": {"binding_id": B,
                         "method": "bootloader_pre_xnu_capture",
                         "relies_on_early_exit": False, "capture_sha256": H,
                         "capture_base": HOLE_B, "capture_length": CHOSEN,
                         "events": [{"seq": 1, "type": "panic_recorded"},
                                    {"seq": 2, "type": "readback_completed"},
                                    {"seq": 3, "type": "xnu_next_boot_started"}]},
            "pool_carve_bundle": c,
            "handoff_sha256": g2.handoff_sha256(x["handoff"]) if x["ok"] else H}

def bundle1():
    b = bundle2()
    del b["gate_version"], b["pool_carve_bundle"], b["handoff_sha256"]
    b["region"].update(firmware_explicit=True, clearable=True,
                       clear_consequence_assessed=True, pool_excluded=True,
                       adt_excluded=True)
    return b

def mut(fn, base=None):
    b = copy.deepcopy(base if base is not None else bundle2()); fn(b)
    return g2.evaluate(b)
def no(res, needle=None):
    return (not res["evidence_ok"]
            and res["formal_authorization"] == "STOP_UNAPPROVED"
            and (needle is None or any(needle in x for x in res["reasons"])))
def ok2(res):
    return res["evidence_ok"] and res["formal_authorization"] == "STOP_UNAPPROVED"

LAUNCH = lambda route="used_payload_not_released": carve(
    "launcher_owned_explicit_for_xnu", "launcher_owned_usable", route)
case("G01 firmware/route-X good, formal still STOP",
     lambda: ok2(g2.evaluate(bundle2())))
case("G02 launcher/route-U good (gap1), no adt_excluded demanded",
     lambda: ok2(g2.evaluate(bundle2(LAUNCH()))))
case("G03 firmware/U and launcher/X also good (4 combos)",
     lambda: ok2(g2.evaluate(bundle2(carve(route="used_payload_not_released"))))
     and ok2(g2.evaluate(bundle2(LAUNCH("exclusion_list_consumed")))))
case("G04 literal v1 good: v1 still passes, v2 refuses (no silent upgrade)",
     lambda: v1gate.evaluate(bundle1())["evidence_ok"]
     and no(g2.evaluate(bundle1()), "gate_version_not_2"))
def migrated():
    b = bundle1()
    for f in g2.LEGACY_BOOLEANS: del b["region"][f]
    good = bundle2()
    b.update(gate_version=2, pool_carve_bundle=good["pool_carve_bundle"],
             handoff_sha256=good["handoff_sha256"])
    return ok2(g2.evaluate(b))
case("G05 v1 good migrated (booleans stripped + carve) does not regress",
     migrated)
case("G06 present-day shape hard-stops (3/4 open, candidate)",
     lambda: no(mut(lambda b: (b["consumer"]["header"].update(status="MISSING"),
                                b["consumer"]["paddr"].update(status="MISSING"),
                                b["region"].update(evidence_level="candidate"))),
                "HARD_STOP_item3"))
case("G07 '188+U narrowed' is not CLOSED",
     lambda: no(mut(lambda b: b["consumer"]["header"].update(
         status="NARROWED_188_PLUS_U", size_bytes=188)), "item3"))
case("G08 correctly-hashed forged handoff refused (hash != provenance)",
     lambda: no(mut(lambda b: b.update(handoff_sha256=g2.handoff_sha256(
         {"origin": "firmware_explicit_for_xnu", "pool_excluded": True}))),
         "not_the_derived_record"))
case("G09 booleans cannot substitute for the carve bundle",
     lambda: no(mut(lambda b: (b.pop("pool_carve_bundle"),
                                b["region"].update(pool_excluded=True,
                                                   adt_excluded=True))),
                "missing_pool_carve_bundle"))
case("G10 carve refused (candidate evidence) stops whole bundle",
     lambda: no(mut(lambda b: b["pool_carve_bundle"]["evidence"]
                    ["hole_ownership"].update(level="candidate")),
                "pool_carve_gate_refused"))
case("G11 launcher carve relabelled firmware refused",
     lambda: no(g2.evaluate(bundle2(LAUNCH(), "firmware_explicit_for_xnu")),
                "no_relabelling"))
case("G12 region differs from carved hole refused",
     lambda: no(mut(lambda b: b["region"].update(reg_length=HOLE_N // 2)),
                "region_differs_from_carved_hole"))
case("G13 consumer differs between gates refused",
     lambda: no(mut(lambda b: b["pool_carve_bundle"].update(
         consumer=consumer(h="cd" * 32))), "consumer_differs"))
case("G14 carve binding mismatch refused",
     lambda: no(g2.evaluate(bundle2(carve(b="other-binding"))),
                "carve_binding_mismatch"))
case("G15 ramoops reuse under launcher label refused",
     lambda: no(mut(lambda b: b["region"].update(reused_ramoops=True),
                    bundle2(LAUNCH())), "ramoops"))
case("G16 candidate region / item4 defined refused",
     lambda: no(mut(lambda b: b["region"].update(evidence_level="candidate")),
                "candidate_is_not")
     and no(mut(lambda b: b["consumer"]["paddr"].update(
         defined_for_target=True)), "separate_adjudication"))
case("G17 linux provenance / four-cell decode mismatch refused",
     lambda: no(mut(lambda b: b["encoding"].update(provenance="linux_2plus2")),
                "provenance")
     and no(mut(lambda b: b["encoding"].update(reg_hex=struct.pack(
         "<IIII", 0, HOLE_B, 0, HOLE_N).hex())), "decode_mismatch"))
case("G18 readback after boot refused",
     lambda: no(mut(lambda b: b["readback"].update(events=[
         {"seq": 1, "type": "panic_recorded"},
         {"seq": 2, "type": "xnu_next_boot_started"},
         {"seq": 3, "type": "readback_completed"}])), "readback_not_between"))
case("G19 early-exit reliance / partial capture refused",
     lambda: no(mut(lambda b: b["readback"].update(relies_on_early_exit=True)),
                "early_exit")
     and no(mut(lambda b: b["readback"].update(capture_length=CHOSEN - 1)),
            "does_not_cover"))
case("G20 legacy boolean in otherwise-good v2 refused",
     lambda: no(mut(lambda b: b["region"].update(pool_excluded=True)),
                "legacy_boolean_removed"))
case("G21 missing handoff hash refused",
     lambda: no(mut(lambda b: b.pop("handoff_sha256")), "handoff_sha256"))
case("G22 non-synthetic / self-approval / malformed fail closed",
     lambda: no(mut(lambda b: b.update(synthetic=False)), "non_synthetic")
     and no(mut(lambda b: b.update(claims_formal_approval=True)), "self_approve")
     and no(g2.evaluate(None)) and no(g2.evaluate([1])))
def v1_negatives_still_refused():
    muts = [lambda b: b["consumer"].update(placement_closed=False),
            lambda b: b["region"].update(other_owners=["UEFI"]),
            lambda b: b["region"].update(chosen_size=HOLE_N + 1),
            lambda b: b["readback"].update(method="xnu_magic_printf"),
            lambda b: b["encoding"].update(chosen_hex="00")]
    for fn in muts:
        a, c = bundle1(), bundle2(); fn(a); fn(c)
        if v1gate.evaluate(a)["evidence_ok"] or g2.evaluate(c)["evidence_ok"]:
            return False
    return True
case("G23 v1 negative shapes still refused by v2 (5 mutations)",
     v1_negatives_still_refused)
case("G24 launcher with inherited pool refused via carve",
     lambda: no(g2.evaluate(bundle2(carve("launcher_owned_explicit_for_xnu",
                                          "inherited_uefi_pool"))),
                "pool_carve_gate_refused"))

# ---------- USBP schema 2 fixtures ----------
def reg_block(schema, batch, fields, base, n=None, raw=None):
    lines = [f"USBP begin schema={schema} batch={batch} "
             f"n={len(fields) if n is None else n}"]
    for i, (name, off) in enumerate(fields):
        lines += [f"USBP try {name}",
                  f"USBP reg {name} addr={base + off:#x} "
                  f"raw={(raw or {}).get(name, i):#x}"]
    return lines + [f"USBP end batch={batch} fields={len(fields)}"]

GCC2 = [(n, o) for n, o, _s, _g in u2.gcc_fields2(u1)]
GCC1 = [(n, o) for n, o, *_ in u1.GCC_FIELDS]
GB = u1.WINDOWS["gcc"][0]

def cdb_block(schema, batch, names, absent=(), n=None, extra=()):
    lines = [f"USBP begin schema={schema} batch={batch} "
             f"n={len(names) if n is None else n}", "USBP try cmddb",
             f"USBP cdb-head version=0x1 magic={u1.CDB_MAGIC:#x} "
             "fnv1a32=0x2 passes=2 identical=1"]
    lines += [f"USBP cdb-rsc {i} slv={i} hdr_off=0 data_off=0 cnt=0 ver=1"
              for i in range(8)]
    data = 9
    for name in names:
        if name in absent:
            lines.append(f"USBP cdb-absent {name}"); data += 1; continue
        slave, ln = (3, 4) if name in ("QUP1", "SN3") else (5, 8)
        lines.append(f"USBP cdb-ent {name} slave={slave} "
                     f"addr={slave << 16:#x} len={ln} "
                     f"aux_words={ln // 4} trunc=0")
        lines += [f"USBP cdb-aux {name} {i} 0x{i:x}" for i in range(ln // 4)]
        data += 1 + ln // 4
    lines += list(extra); data += len(extra)
    return lines + [f"USBP end batch={batch} fields={data}"]

S2G = lambda **kw: reg_block(2, "p1a-gcc-merged", GCC2, GB, **kw)
S2C = lambda **kw: cdb_block(2, "p1c-cmddb-merged", u2.CDB_NAMES2,
                             absent=kw.pop("absent", ("SN3",)), **kw)
case("U01 design self-check clean (34/12, GDSCR first, no SE5 DFSR)",
     lambda: u2.validate_design2() == [])
case("U02 schema2 GCC 34 complete, shared vote once, SE13 in",
     lambda: (lambda d: d["complete"] and len(d["records"]) == 34
              and "qup_vote_shared" in d["records"]
              and "se13_rcg_dfsr" in d["records"])(u2.parse_block(S2G())))
case("U03 schema1 GCC 28 sample still complete via frozen parser",
     lambda: (lambda d: d["complete"] and len(d["records"]) == 28
              and "qup_vote" in d["records"]
              and not any("se13" in k for k in d["records"]))(
         u2.parse_block(reg_block(1, "p1a-gcc", GCC1, GB))))
case("U04 schema2 CMD DB 12 complete; SN3 absent normal, QUP1 no BCM claim",
     lambda: (lambda d: d["complete"] and d["anomalies"] == [])(
         u2.parse_block(S2C())))
case("U05 schema1 CMD DB 10 sample still complete",
     lambda: u2.parse_block(cdb_block(1, "p1c-cmddb", u1.CDB_NAMES))["complete"])
case("U06 old batch name in schema2 / merged name in schema1 refused",
     lambda: not u2.parse_block(reg_block(2, "p1a-gcc", GCC2, GB))["complete"]
     and not u2.parse_block(reg_block(1, "p1a-gcc-merged", GCC2, GB))["complete"])
case("U07 old counts n=28 / n=10 in schema2 refused",
     lambda: not u2.parse_block(S2G(n=28))["complete"]
     and not u2.parse_block(S2C(n=10))["complete"])
case("U08 old field name qup_vote in schema2 refused (no alias)",
     lambda: not u2.parse_block(reg_block(
         2, "p1a-gcc-merged",
         [("qup_vote" if n == "qup_vote_shared" else n, o) for n, o in GCC2],
         GB))["complete"])
case("U09 missing SE13 field refused",
     lambda: not u2.parse_block(reg_block(2, "p1a-gcc-merged", GCC2[:-1],
                                          GB, n=34))["complete"])
case("U10 duplicate shared vote refused",
     lambda: not u2.parse_block(reg_block(
         2, "p1a-gcc-merged", GCC2 + [GCC2[27]], GB, n=34))["complete"])
case("U11 wrong SE13 address is an error",
     lambda: not u2.parse_block(reg_block(
         2, "p1a-gcc-merged",
         [(n, o + 4 if n == "se13_rcg_cmd" else o) for n, o in GCC2],
         GB))["complete"])
def hang():
    lines = S2G()
    i = lines.index("USBP try se13_rcg_cmd")
    d = u2.parse_block(lines[:i + 1])
    return (not d["complete"] and d["hung_at"] == "se13_rcg_cmd"
            and len(d["records"]) == 29)
case("U12 hang at SE13 try-line: incomplete, named, partial kept", hang)
case("U13 hardware anomalies are not errors (GDSCR/alpha)",
     lambda: (lambda d: d["complete"] and len(d["anomalies"]) == 2)(
         u2.parse_block(S2G(raw={"gdscr": 6, "gpll0_alpha": 0x10000}))))
case("U14 SN3 present = anomaly, still complete, never required",
     lambda: (lambda d: d["complete"]
              and any("collect-only" in a for a in d["anomalies"]))(
         u2.parse_block(S2C(absent=()))))
case("U15 QUP1 absent = anomaly, complete",
     lambda: (lambda d: d["complete"]
              and any("QUP1 absent" in a for a in d["anomalies"]))(
         u2.parse_block(S2C(absent=("SN3", "QUP1")))))
case("U16 unrequested CMD DB name refused",
     lambda: not u2.parse_block(S2C(extra=["USBP cdb-absent CXO"]))["complete"])
case("U17 duplicate deduplicated name SN2 refused",
     lambda: not u2.parse_block(S2C(extra=["USBP cdb-absent SN2"]))["complete"])
case("U18 cdb-error stops cleanly, no partial guess demanded",
     lambda: (lambda d: d["complete"] and d["records"].get("error") == "bounds")(
         u2.parse_block(["USBP begin schema=2 batch=p1c-cmddb-merged n=12",
                         "USBP try cmddb", "USBP cdb-error bounds",
                         "USBP end batch=p1c-cmddb-merged fields=1"])))
case("U19 GENI/KBP/write batches have no schema2 row type",
     lambda: all(not u2.parse_block(
         [f"USBP begin schema=2 batch={b} n=1"])["complete"]
         for b in ("k1b-se13-geni", "kbp", "w-kb-rom", "p2-i2c")))
case("U20 schema 3 / malformed first line refused",
     lambda: not u2.parse_block(
         ["USBP begin schema=3 batch=p1a-gcc-merged n=34"])["complete"]
     and not u2.parse_block(["hello"])["complete"]
     and not u2.parse_block([])["complete"])
case("U21 unchanged batches complete in schema2 (IDR/SMR/VBUS)",
     lambda: u2.parse_block(reg_block(
         2, "p1b1-smmu-idr", [(n, o) for n, o, *_ in u1.SMMU_IDR_FIELDS],
         u1.WINDOWS["smmu"][0]))["complete"]
     and u2.parse_block(["USBP begin schema=2 batch=p1b2-smmu-smr n=2",
                         "USBP try smmu_grp0",
                         "USBP smmu-grp 0 smr=0x1 s2cr=0x2",
                         "USBP try smmu_grp1",
                         "USBP smmu-grp 1 smr=0x3 s2cr=0x4",
                         "USBP end batch=p1b2-smmu-smr fields=2"])["complete"]
     and u2.parse_block(["USBP begin schema=2 batch=p0-vbus n=1",
                         "USBP vbus cond=charger mv=5000 ma=na online=yes",
                         "USBP end batch=p0-vbus fields=1"])["complete"])
def end_bad():
    a = S2G(); a[-1] = "USBP end batch=p1a-gcc-merged fields=33"
    b = S2G(); b.insert(3, "USBP frobnicate x")
    c = [l for l in S2G() if l != "USBP try gdscr"]
    return not any(u2.parse_block(x)["complete"] for x in (a, b, c))
case("U22 end-count mismatch / unknown line / reg without try refused", end_bad)
case("U23 inconsistent aux_words refused",
     lambda: not u2.parse_block([l.replace("aux_words=2", "aux_words=1", 1)
                                 if "cdb-ent SN2" in l else l
                                 for l in S2C()])["complete"])
case("U24 page lines uncounted in schema2",
     lambda: u2.parse_block(S2G()[:10] + [u1.PAGE] + S2G()[10:])["complete"])

def inventory_xcheck():
    inv = json.loads((HERE.parent / "c-probe-merged" / "inventory.json")
                     .read_text())["items"]
    gcc = [x for x in inv if x["batch"] == "p1a-gcc-merged"]
    cdb = [x for x in inv if x["batch"] == "p1c-cmddb-merged"
           and x["id"] not in ("cmddb_head", "cmddb_rsc_8")]
    return ([x["id"] for x in gcc] == [n for n, _o in GCC2]
            and [x["addr"] for x in gcc] == [GB + o for _n, o in GCC2]
            and [x["id"][6:] for x in cdb] == u2.CDB_NAMES2)
case("U25 schema2 tables == c-probe-merged inventory (ids/addrs/order)",
     inventory_xcheck)

if __name__ == "__main__":
    bad = []
    for name, fn in cases:
        try:
            ok = bool(fn())
        except Exception as e:                       # noqa: BLE001
            ok, name = False, f"{name}  EXC {e!r}"
        print(("PASS " if ok else "FAIL ") + name)
        if not ok: bad.append(name)
    print(f"{len(cases) - len(bad)}/{len(cases)} passed; "
          f"first failure: {bad[0] if bad else 'none'}")
    sys.exit(1 if bad else 0)
