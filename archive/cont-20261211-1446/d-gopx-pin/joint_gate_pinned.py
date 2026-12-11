#!/usr/bin/env python3
"""UNAPPROVED offline joint gate, GOPX-pin repair copy (2026-12-11,
cont-20261211-1446 line D): merged probe inventory (76) x unified
probe parser v2.2 x USBP schema-2 draft x GOPX v2.2-gopx-draft.

ISOLATED COPY of cont-20261211-1439/b-probe-parser/joint_gate.py
(13562 B, sha256 84db1c4217e1f5bb0adc4a360a7417d0091b8f0fc8af803da60f31901a9d5478),
which stays untouched and in place; this file replaces nothing. The only
functional change closes the gap found in cont-20261211-1446/a-pr-report.txt:
the GOPX draft parser that the 45-case collision tests exercise was absent
from PINNED and was loaded by path with no hash check, so its drift would
not STOP anything. Here all five inputs are pinned by full 64-hex sha256
AND byte length, each file is read exactly once, and the module/JSON is
built from those verified bytes (no hash-then-reread window in this gate).
evaluate() still does not parse GOPX lines -- J1 refuses them as foreign --
so pinning GOPX makes the gate fail closed on a file it does not execute
for parsing. That coupling is deliberate for this draft (one table is the
identity ledger the collision tests must go through); splitting a
test-only table is an adjudication choice, not done silently here.
Residual: usbp_schema2._load_v1() internally still hashes then re-reads
the schema-1 file; that draft is not edited here, so the no-reread claim
covers this gate's own loads only.

ISOLATED DRAFT, replaces nothing, compiled into nothing. The in-use v2.1
probe/parser, unified v2.2 (pending adjudication), USBP schema 1/2 and the
76-item inventory are loaded read-only and hash-pinned; drift = STOP.
No Pad, no MMIO/I2C/RPMh, no write path, no device value is invented here:
this only checks whether *transcribed lines* jointly cover the inventory.

Why a gate and not a merge: as of STATUS 14:32 there are THREE mutually
unintelligible line families and two different things called "v2.2"
(unified UFSGEO vs GOPX draft). Merging them into one parser is an
adjudication (version number, banner, schema, probe build), not routine
work. This gate therefore (a) runs each family through its own pinned
parser, (b) adds only inventory-level rules the family parsers demonstrably
lack (each labelled J1.. in DESIGN.txt), (c) emits a 76-item ledger where
anything not collected is the string "missing" with a reason -- never a
null value, never a guessed number, and "absent" (device said no) is kept
distinct from "missing" (nobody collected it).

Honest limits, in the result itself: there is no in-band run binding
between a probe section and USBP blocks, and USBP has no checksum, so a
clean result is PARSED_UNBOUND, never evidence that the pieces came from
one run or were transcribed correctly. FNV is not authentication.
"""
import hashlib
import json
import types
from pathlib import Path

ROOT = Path(__file__).parents[2]
APPROVAL_STATUS = "UNAPPROVED_DRAFT_NOT_IN_USE"
MISSING = "missing"
# name -> (path, full sha256, bytes). Full hashes only: an 8-hex prefix
# (as in the 1439 DESIGN.txt) is a label, not a pin. Identity is the
# triple (sha256, probe_version, schema): on a non-GOPX banner the
# unified and GOPX parsers both emit schema yudi-probe-v2-parsed/1, so
# schema alone cannot tell the two "v2.2"s apart (test P10).
PINNED = {
    "unified_v22": (ROOT / "cont-batch-20261211-1248/b-probe-parser-unified-v22.py",
                    "d76fa9f0e53a163b8388ebaf23a3cca14e78e47007ca5829c34473362ad8e14b",
                    50026),
    "gopx": (ROOT / "cont-20261211-1432/e-gop-probe/probe_parser_v22_draft.py",
             "12dcb24bc15b2afd5bfddc351cfbd3c00085094e5eb0985399429e2d3feca647",
             43334),
    "usbp2": (ROOT / "cont-20261211-1424/f-gate-schema/usbp_schema2.py",
              "05409de5d99dd4c950b32a47b671444be86b19bf7aa2caca86d9ddf71d7d1535",
              14056),
    "usbp1": (ROOT / "usb-probe-20261211-batch2e/usb_probe_design.py",
              "9da2214071a211e734cfbac11d2bef70c2abbee5d11dd212bd528474ca348db6",
              19991),
    "inventory": (ROOT / "cont-20261211-1424/c-probe-merged/inventory.json",
                  "c96558846db281466d925af6a1dda6c8faefd551b173cf6872371c360610b58d",
                  57283),
}
VBUS_ID = {"no-peripheral": "usb_vbus_no_peripheral",
           "peripheral": "usb_vbus_peripheral", "charger": "usb_vbus_charger"}
# Batches with a parser today. Everything else stays missing by design:
# KBP/GENI and the KB write batch have no row type in any parser, and the
# 14 blocked items must never acquire one by the back door.
PARSED_BATCHES = ("p0-vbus", "p1a-gcc-merged", "p1b1-smmu-idr",
                  "p1b2-smmu-smr", "p1c-cmddb-merged")
FOREIGN = ("USBP ", "KBP ", "KB ", "GOPX ")


def _load(pinned=None):
    """Verify every pin and build modules from the verified bytes.

    `pinned` exists only so synthetic tests can point a pin at a mutated
    temporary copy; production callers pass nothing. Any missing file,
    length change or hash drift -- GOPX included -- is a STOP naming the
    input, before any parsing happens."""
    mods = {}
    for name, (path, want, nbytes) in (PINNED if pinned is None
                                       else pinned).items():
        if len(want) != 64:
            return None, f"STOP pinned {name} pin is not a full sha256"
        try:
            data = path.read_bytes()
        except OSError:
            return None, f"STOP pinned {name} unavailable"
        if len(data) != nbytes or hashlib.sha256(data).hexdigest() != want:
            return None, f"STOP pinned {name} drifted"
        if name == "inventory":
            mods[name] = json.loads(data.decode("utf-8"))
            continue
        mod = types.ModuleType(f"joint_{name}")
        mod.__file__ = str(path)
        exec(compile(data, str(path), "exec"), mod.__dict__)
        mods[name] = mod
    return mods, None


def _ledger(items):
    out = {}
    for it in items:
        if it["batch"] == "NO-BATCH-BLOCKED":
            st, why = "blocked_no_row_type", "inventory: no batch, parser NONE"
        elif it["batch"] not in PARSED_BATCHES:
            st, why = "no_parser", f"{it['batch']} has no row type in any pinned parser"
        else:
            st, why = MISSING, "batch not supplied"
        out[it["id"]] = {"batch": it["batch"], "status": st, "value": MISSING,
                         "reason": why}
    return out


def evaluate(probe_text=None, blocks=(), expected_batches=PARSED_BATCHES):
    """probe_text: one [probe-v2/start]..[end] transcription or None.
    blocks: iterable of USBP blocks, each a list of lines.
    Returns errors (malformed/forbidden), incomplete (faithful but short),
    residuals (cannot be checked at this layer) and the 76-item ledger."""
    mods, stop = _load()
    d = {"approval_status": APPROVAL_STATUS, "errors": [], "incomplete": [],
         "residuals": [], "ledger": {}, "probe": MISSING, "batches": {},
         "joint_status": "STOP"}
    if stop:
        d["errors"].append(stop)
        return d
    v22, u2, u1, inv = (mods["unified_v22"], mods["usbp2"], mods["usbp1"],
                        mods["inventory"])
    err, inc = d["errors"].append, d["incomplete"].append
    led = d["ledger"] = _ledger(inv["items"])
    if len(led) != 76:
        err(f"inventory has {len(led)} items, not 76")
    d["residuals"] += [
        "no in-band run binding between probe section and USBP blocks: "
        "same-run origin is missing, a clean parse is PARSED_UNBOUND",
        "USBP has no checksum (end fields= counts lines only): a flipped "
        "raw= digit is undetectable at this layer",
        "FNV in the probe section is a transcription check, not authentication",
    ]

    # ---- probe section -------------------------------------------------
    if probe_text is None:
        inc("probe section missing")
    else:
        # J1: the unified parser errors on foreign lines INSIDE the section
        # but merely counts them as outside noise, so USBP/GOPX lines pasted
        # after [probe-v2/end] parse valid and vanish. Refuse them anywhere.
        for line in probe_text.splitlines():
            if line.startswith(FOREIGN):
                err(f"foreign line in probe text (would be dropped as noise "
                    f"outside the section): {line!r}")
                break
        p = v22.Parser(probe_text, {}).parse()
        d["probe"] = {"valid": p["valid"], "version": p.get("probe_version"),
                      "mode": p["mode"], "schema": p["schema"],
                      "lines_outside_section": p["lines_outside_section"],
                      "errors": p["errors"],
                      "evidence_missing": sorted(
                          k for k, v in p["evidence"].items() if v == MISSING)}
        if not p["valid"]:
            err(f"unified v2.2 parser refused the probe section: {p['errors'][:3]}")

    # ---- USBP blocks ---------------------------------------------------
    seen = {}
    for lines in blocks:
        lines = [l for l in lines if l != ""]
        b = u2.parse_block(lines)
        batch = b.get("batch")
        if batch in seen:
            err(f"duplicate batch {batch} (two snapshots cannot be averaged)")
            continue
        if batch is not None:
            seen[batch] = (lines, b)
        d["batches"][str(batch)] = {"complete": b["complete"],
                                    "errors": b["errors"],
                                    "anomalies": b["anomalies"],
                                    "hung_at": b["hung_at"]}
        if b.get("schema") not in (None, "yudi-usb-probe/2"):
            # J2: schema 1 is a different, smaller collection (28/10). It is
            # not "the merged inventory with nulls"; refuse it here.
            err(f"{batch}: schema {b.get('schema')!r} is not the merged "
                "schema 2; old records are not up-converted")
        if b["errors"]:
            (inc if b["hung_at"] else err)(
                f"{batch}: {'hung at ' + str(b['hung_at']) if b['hung_at'] else ''}"
                f" {b['errors'][:3]}")
    for batch in seen:
        if batch not in PARSED_BATCHES:
            err(f"batch {batch} has no inventory parser row type")
    for batch in expected_batches:
        if batch not in seen:
            inc(f"batch {batch} missing")

    def collected(iid, value, status="collected"):
        led[iid].update(status=status, value=value, reason=None)

    if "p0-vbus" in seen:
        lines, b = seen["p0-vbus"]
        if any(l.startswith("USBP try ") for l in lines):
            err("p0-vbus: try line in a no-SoC-transaction batch "
                "(schema 2 clears pending unconditionally)")  # J3
        conds = {}
        for o in b["records"].get("obs", []):
            conds.setdefault(o["cond"], []).append(o)
        for cond, iid in VBUS_ID.items():
            if cond in conds:
                collected(iid, conds[cond])
            else:
                led[iid]["reason"] = "condition not observed"
        if b["complete"] and len(conds) != 3:
            # J4: schema 2 only checks len(obs)==n (n=1..8), so one charger
            # line, or three charger lines, is "complete" against a
            # 3-condition inventory.
            inc(f"p0-vbus complete in schema 2 with conditions "
                f"{sorted(conds)}, inventory wants all 3")

    for batch in ("p1a-gcc-merged", "p1b1-smmu-idr"):
        if batch in seen:
            _, b = seen[batch]
            for name, rec in b["records"].items():
                if name in led:
                    collected(name, rec)
                else:
                    err(f"{batch}: parser field {name} not an inventory id")
            if b["hung_at"]:
                for iid, e in led.items():
                    if e["batch"] == batch and e["status"] == MISSING:
                        e["reason"] = f"hung at try {b['hung_at']}; not read"

    if "p1b2-smmu-smr" in seen:
        lines, b = seen["p1b2-smmu-smr"]
        order = [int(l.split()[2]) for l in lines
                 if l.startswith("USBP smmu-grp ")]
        if order != sorted(order):
            err(f"p1b2 groups out of order {order} (schema 2 sorts before "
                "checking, so a reordered transcription passes)")  # J5
        if "p1b1-smmu-idr" not in seen:
            inc("p1b2 without p1b1: N was supposed to be derived offline "
                "from the IDR snapshot, dependency missing")
        d["residuals"].append(
            "p1b2 n is not checkable against IDR raw values here (no pinned "
            "IDR decode); N provenance is missing, not verified")
        if b["records"]:
            # One smmu-grp line carries two inventory items.
            collected("smmu_smr_n", {i: r["smr"] for i, r in b["records"].items()},
                      "collected" if b["complete"] else "partial")
            collected("smmu_s2cr_n", {i: r["s2cr"] for i, r in b["records"].items()},
                      "collected" if b["complete"] else "partial")

    if "p1c-cmddb-merged" in seen:
        lines, b = seen["p1c-cmddb-merged"]
        r = b["records"]
        tries = [l[9:] for l in lines if l.startswith("USBP try ")]
        if tries != ["cmddb"]:
            err(f"p1c try lines {tries} != ['cmddb'] (schema 2 accepts any "
                "try name before cdb-head)")  # J3
        if "error" in r:
            if set(r) - {"error"}:
                # J6: schema 2 skips all completeness when error is present,
                # so cdb-error plus partial entries is "complete".
                err("p1c cdb-error with partial records beside it: bounds "
                    "failure must yield no half snapshot")
            inc(f"p1c stopped on device: cdb-error {r['error']}; all 14 "
                "items missing (schema 2 calls this block complete)")
            for e in led.values():
                if e["batch"] == "p1c-cmddb-merged":
                    e["reason"] = f"cdb-error {r['error']}, nothing extracted"
        else:
            head = r.get("head")
            if head:
                # J7: magic mismatch / non-identical passes are anomalies in
                # schema 2 and the block still completes; the inventory says
                # a non-identical two-pass snapshot is discarded.
                if head["magic"] != u1.CDB_MAGIC:
                    err("p1c cdb-head magic mismatch (anomaly-only in schema 2)")
                if head["passes"] != 2 or not head["identical"]:
                    err("p1c two passes not identical: snapshot must be "
                        "discarded (anomaly-only in schema 2)")
                collected("cmddb_head", head)
            for a in b["anomalies"]:
                if "leaves the region" in a:
                    err(f"p1c {a} (anomaly-only in schema 2)")  # J7
            for i, rsc in (r.get("rsc") or {}).items():
                # J7: schema 2 never looks at data_off at all, though the
                # design says every offset is checked against the region.
                if rsc["data_off"] > u1.WINDOWS["cmddb"][1]:
                    err(f"p1c rsc {i} data_off leaves the region "
                        "(unchecked in schema 2)")
            if r.get("rsc"):
                collected("cmddb_rsc_8", r["rsc"],
                          "collected" if len(r["rsc"]) == 8 else "partial")
            for name, ent in r.get("ent", {}).items():
                iid = f"cmddb_{name}"
                if iid not in led:
                    err(f"p1c name {name} has no inventory id {iid}")
                elif ent is None:
                    collected(iid, "absent", "absent_recorded")
                else:
                    collected(iid, ent)

    d["counts"] = {}
    for e in led.values():
        d["counts"][e["status"]] = d["counts"].get(e["status"], 0) + 1
    d["joint_status"] = ("REFUSED" if d["errors"] else
                         "INCOMPLETE" if d["incomplete"] else "PARSED_UNBOUND")
    return d
