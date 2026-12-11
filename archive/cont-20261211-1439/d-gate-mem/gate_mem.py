#!/usr/bin/env python3
"""UNAPPROVED isolated overlay: GOPX identity evidence gate + display row in
a unified memory ledger (yudi 2026-12-11, post 7612395106 follow-up).

Consumes the dict produced by the 1432E GOPX DRAFT parser
(probe_parser_v22_draft.py); it does not modify that draft, the in-use
v2.1 probe/parser, or any formal ledger, and it never touches hardware.

Three layers, deliberately kept in separate accounts:

1. boot_replay   -- the draft parser's DarwinBoot selection/BootVideo
                    replay, preserved verbatim.  This overlay never
                    rewrites it: a log can be faithful (valid=true) and
                    replay FIELDS-OK while still being refused as display
                    *evidence* below.
2. identity_gate -- HARD REJECT of a claimed display (bootvideo ==
                    FIELDS-OK) when *which handle* the fields came from
                    is unknown, ambiguous or self-contradictory:
                      G1 handle enumeration failed / empty / selected
                         instance not in the handle table (matches=0);
                      G2 selected instance_matches != 1 (e.g. 2: the same
                         instance sits on two handles);
                      G3 console_handle_idx disagrees with the console
                         route (different idx, listed-but-untrusted,
                         trusted-but-unlisted, or null handle listed).
                    Scope: only a FIELDS-OK display claim is gated.
                    NO-GOP-VIDEO-ZERO stays NO-DISPLAY (enumeration
                    legitimately finds nothing there); other replay
                    outcomes are carried through unaccepted, never
                    promoted.  Ambiguity on the *unselected* route is a
                    warning, not a reject: the selected object is pinned
                    either way (flagged for ruling, see report).
3. memory_ledger -- one row table over every range the same parsed run
                    carries (EFI descriptors, FDT memory regs, reserved
                    nodes, memreserve, initrd, probe IMAGE) plus the
                    display row, with source (route / call level / handle
                    idx / statuses / collection environment) and ownership
                    reconciliation.  The framebuffer extent that is
                    hard-checked is the exact consumer extent
                    [fb_base, fb_base + stride_px*4*height) per the 1432C
                    field table; the declared fb_bytes extent is reported
                    separately (spill = warning + E6 framebuffer withheld,
                    provider must crop to exact anyway).

Ownership is RECONCILED only when the exact extent lies in exactly one
EFI descriptor of type 0 (EfiReservedMemoryType) or 11 (EfiMemoryMappedIO)
in a structurally sound map (no overlapping / zero-page / unaligned /
overflowing descriptors) and overlaps no probe IMAGE, initrd or
non-splash FDT reserved reg.  Outside the map, spanning descriptors,
conventional/boot-services/other types, missing map: NOT reconciled,
with the reason named.  Splash/cont_splash containment only governs
splash-tail reclaim eligibility (1432C: not-containing stops reclaim,
does not block BootVideo/D1), so it is recorded, not used to reject the
display.  Tail reclaim conditions here are the 1432C table's (splash
fully contains FB + EfiReserved descriptor + keep max(FB, 24 MiB));
the consumer source was not re-read this round.

screen_usable is "unproven" in EVERY outcome, including the best one:
no FB write, no backlight observation, no ExitBootServices persistence,
no /arm-io.  hardware_evidence is always False: this is an unapproved
draft overlay exercised on synthetic lines only.
"""
import json
import sys

U64 = 1 << 64
PAGE = 4096
EFI_TYPES = {0: "EfiReservedMemoryType", 1: "EfiLoaderCode", 2: "EfiLoaderData",
             3: "EfiBootServicesCode", 4: "EfiBootServicesData",
             5: "EfiRuntimeServicesCode", 6: "EfiRuntimeServicesData",
             7: "EfiConventionalMemory", 8: "EfiUnusableMemory",
             9: "EfiACPIReclaimMemory", 10: "EfiACPIMemoryNVS",
             11: "EfiMemoryMappedIO", 12: "EfiMemoryMappedIOPortSpace",
             13: "EfiPalCode", 14: "EfiPersistentMemory", 15: "EfiUnacceptedMemoryType"}
RECONCILED_TYPES = (0, 11)          # reserved / MMIO only; all else unproven
CALL_LEVEL = {"console": "HandleProtocol(ConsoleOutHandle)",
              "locate": "LocateProtocol"}
MISSING = "missing"


def _rng(start, size):
    return {"start": start, "size": size, "end": start + size}


def _contains(outer, inner):
    return outer["start"] <= inner["start"] and inner["end"] <= outer["end"]


def _overlaps(a, b):
    return a["size"] > 0 and b["size"] > 0 and a["start"] < b["end"] and b["start"] < a["end"]


def _trusted(v):
    return isinstance(v, dict) and v.get("status") == 0 and v.get("gop") == "present"


def _ledger_rows(d):
    """Every range this parsed run carries, one schema. No guessed rows:
    absent sources simply contribute none and are named in sources_absent."""
    rows, absent = [], []
    mm = d.get("memory_map")
    if isinstance(mm, dict) and mm.get("entries_list") is not None and not mm.get("unavailable"):
        for i, e in enumerate(mm["entries_list"]):
            rows.append({"kind": "efi-descriptor", "id": f"efi[{i}]",
                         "range": _rng(e["start"], e["pages"] * PAGE),
                         "efi_type": e["type"],
                         "efi_type_name": EFI_TYPES.get(e["type"], f"unknown({e['type']})"),
                         "pages": e["pages"], "attr": e["attr"],
                         "source": "GetMemoryMap of the running firmware "
                                   "(self-built FD = its own static table)"})
    else:
        absent.append("efi-memory-map")
    fdt = (d.get("fdt_summaries") or [{}])[0]
    if fdt.get("memory_regs"):
        for i, r in enumerate(fdt["memory_regs"]):
            rows.append({"kind": "fdt-memory", "id": f"fdt-memory[{i}]",
                         "range": _rng(r["base"], r["size"]), "source": "FDT /memory reg"})
    else:
        absent.append("fdt-memory")
    nodes = fdt.get("reserved_nodes")
    if nodes:
        for n in nodes:
            for j, r in enumerate(n.get("reg") or []):
                rows.append({"kind": "fdt-reserved", "id": f"rsv:{n['name']}[{j}]",
                             "name": n["name"], "label": n.get("label"),
                             "flags": n.get("flags", []),
                             "range": _rng(r["base"], r["size"]),
                             "source": "FDT /reserved-memory reg"})
            if not n.get("reg"):
                rows.append({"kind": "fdt-reserved-dynamic", "id": f"rsv:{n['name']}",
                             "name": n["name"], "label": n.get("label"),
                             "range": None, "alloc": n.get("alloc", []),
                             "source": "FDT dynamic pool; allocated address not in FDT"})
    else:
        absent.append("fdt-reserved")
    for i, r in enumerate(fdt.get("memreserve") or []):
        rows.append({"kind": "fdt-memreserve", "id": f"memreserve[{i}]",
                     "range": _rng(r["base"], r["size"]), "source": "FDT memreserve block"})
    ir = fdt.get("initrd") or {}
    if "start" in ir and "end" in ir:
        rows.append({"kind": "initrd", "id": "initrd",
                     "range": _rng(ir["start"], ir["end"] - ir["start"]),
                     "source": "FDT /chosen initrd"})
    else:
        absent.append("initrd")
    img = d.get("image")
    if isinstance(img, dict) and img.get("base") is not None:
        rows.append({"kind": "probe-image", "id": "probe-image",
                     "range": _rng(img["base"], img["size"]),
                     "source": "LoadedImage of the probe itself, not ABL/kernel"})
    else:
        absent.append("probe-image")
    return rows, absent


def _map_problems(descs):
    p = []
    for r in descs:
        g = r["range"]
        if r["pages"] <= 0:
            p.append(f"{r['id']}: pages<=0")
        if g["start"] % PAGE:
            p.append(f"{r['id']}: start not 4KiB aligned")
        if g["end"] > U64:
            p.append(f"{r['id']}: end overflows u64")
        if r["efi_type"] not in EFI_TYPES:
            p.append(f"{r['id']}: unknown EFI type {r['efi_type']}")
    s = sorted(descs, key=lambda r: r["range"]["start"])
    for a, b in zip(s, s[1:]):
        if _overlaps(a["range"], b["range"]):
            p.append(f"{a['id']} overlaps {b['id']}")
    return p


def evaluate(d):
    """parsed draft-parser dict -> overlay verdict dict (JSON-serialisable)."""
    out = {"schema": "yudi-gopx-evidence-memory-ledger/1-draft-UNAPPROVED",
           "hardware_evidence": False, "screen_usable": "unproven",
           "unproven_always": ["fb_write_visible", "panel_lit_backlight",
                               "persistence_exitbs", "arm_io_node"],
           "boot_replay": None, "identity_gate": None, "display_row": None,
           "memory_ledger": None, "overall": None, "e6_framebuffer": MISSING}
    rows, absent = _ledger_rows(d)
    out["memory_ledger"] = {"rows": rows, "sources_absent": absent,
                            "display": None, "status": "NO-DISPLAY-ROW"}
    x = d.get("gopx")
    if not d.get("valid") or not isinstance(x, dict) or "darwinboot_derived" not in x:
        out["identity_gate"] = {"status": "REJECT",
                                "reasons": ["input not a valid GOPX draft parse"]}
        out["overall"] = "REJECT"
        return out
    der = x["darwinboot_derived"]
    sel, gate = der["selected_route"], der["bootvideo"]
    out["boot_replay"] = {"selected_route": sel, "bootvideo": gate,
                          "d1_geometry": der.get("d1_geometry"),
                          "note": "draft parser replay, preserved verbatim; "
                                  "valid/FIELDS-OK never means usable"}
    if gate == "NO-GOP-VIDEO-ZERO":
        out["identity_gate"] = {"status": "NO-DISPLAY", "reasons": [],
                                "note": "no display claimed; empty enumeration "
                                        "is legitimate here, not a reject"}
        out["overall"] = "NO-DISPLAY"
        return out
    if gate != "FIELDS-OK" or sel not in ("console", "locate"):
        out["identity_gate"] = {"status": "REJECT",
                                "reasons": [f"boot replay is {gate}, not FIELDS-OK"]}
        out["overall"] = "REJECT"
        return out

    h, c, v = x["handles"], x["console"], x[sel]
    other = x["locate" if sel == "console" else "console"]
    reasons, warnings = [], []
    # G1: which handle must be knowable at all
    if h["status"] != 0:
        reasons.append(f"G1 handle enumeration failed status=0x{h['status']:x}: "
                       "which handle the fields came from is unknown")
    elif h["count"] <= 0:
        reasons.append("G1 handle enumeration empty (status 0, count 0): "
                       "selected instance is on no listed handle")
    elif v["instance_matches"] == 0 or v["instance_idx"] < 0:
        reasons.append(f"G1 selected {sel} instance not in handle table "
                       f"(idx={v['instance_idx']}, matches={v['instance_matches']})")
    # G2: exactly one handle for the selected instance
    elif v["instance_matches"] != 1:
        reasons.append(f"G2 selected {sel} instance_matches={v['instance_matches']} != 1: "
                       "same instance on multiple handles, handle ambiguous")
    # G3: console handle idx must agree with the console route, both ways
    chi = h["console_handle_idx"]
    if h["status"] == 0:
        if c.get("handle") == "null" and chi >= 0:
            reasons.append(f"G3 ConsoleOutHandle null but console_handle_idx={chi}")
        elif _trusted(c) and chi != c["instance_idx"]:
            reasons.append(f"G3 console_handle_idx={chi} != console instance_idx="
                           f"{c['instance_idx']}")
        elif not _trusted(c) and chi >= 0:
            reasons.append(f"G3 console handle listed at idx={chi} but console route "
                           f"untrusted (status=0x{c['status']:x}, gop={c['gop']})")
    if _trusted(other) and other["instance_matches"] != 1:
        warnings.append(f"unselected route instance_matches={other['instance_matches']}: "
                        "recorded, selected object still pinned (ruling pending)")
    if h.get("protocol_fail"):
        warnings.append(f"protocol_fail={h['protocol_fail']}: handle table has "
                        "unidentified entries; selected handle still pinned")
    if x.get("anomalies"):
        warnings.append(f"draft parser anomalies carried, not upgraded: {x['anomalies']}")
    out["identity_gate"] = {"status": "REJECT" if reasons else "OK",
                            "reasons": reasons, "warnings": warnings}
    if reasons:
        out["overall"] = "REJECT"
        out["memory_ledger"]["status"] = "DISPLAY-ROW-WITHHELD-IDENTITY-REJECT"
        return out

    m, i = v["mode"], v["info"]
    exact = _rng(m["fb_base"], i["stride_px"] * 4 * i["height"])
    declared = _rng(m["fb_base"], m["fb_bytes"])
    env = (d.get("evidence") or {}).get("F9_collection_environment", MISSING)
    row = {"kind": "display-framebuffer", "id": "display",
           "range": exact, "declared_range": declared,
           "geometry": {"width": i["width"], "height": i["height"],
                        "stride_px": i["stride_px"], "row_bytes": i["stride_px"] * 4,
                        "format": i["format"], "mode": m["mode"],
                        "max_mode": m["max_mode"], "size_of_info": m["size_of_info"]},
           "source": {"selected_route": sel, "call_level": CALL_LEVEL[sel],
                      "handle_table": "LocateHandleBuffer(ByProtocol) + "
                                      "per-handle HandleProtocol",
                      "handle_idx": v["instance_idx"],
                      "console_handle_idx": chi,
                      "instance_matches": v["instance_matches"],
                      "handles_status": h["status"], "handles_count": h["count"],
                      "route_status": v["status"],
                      "console_status": c["status"],
                      "locate_status": x["locate"]["status"],
                      "same_instance": x["same_instance"],
                      "collection_environment": env,
                      "query_mode": "not called", "fb_access": "none"}}
    out["display_row"] = row
    rows.append(row)

    descs = [r for r in rows if r["kind"] == "efi-descriptor"]
    problems = _map_problems(descs)
    disp = {"map_problems": problems, "descriptor": None, "conflicts": [],
            "warnings": [], "splash": None, "reuse_protection": "unproven"}
    out["memory_ledger"]["display"] = disp
    status = None
    if not descs:
        status = "UNPROVEN-NO-MEMORY-MAP"
    elif problems:
        status = "UNPROVEN-MAP-NOT-STRUCTURALLY-SOUND"
    else:
        hit = [r for r in descs if _overlaps(r["range"], exact)]
        if not hit:
            status = "UNPROVEN-FB-OUTSIDE-MEMORY-MAP"
        elif len(hit) > 1 or not _contains(hit[0]["range"], exact):
            status = "UNPROVEN-FB-NOT-IN-ONE-DESCRIPTOR"
            disp["descriptor"] = [r["id"] for r in hit]
        elif hit[0]["efi_type"] not in RECONCILED_TYPES:
            status = f"UNPROVEN-FB-IN-{hit[0]['efi_type_name']}"
            disp["descriptor"] = hit[0]["id"]
        else:
            disp["descriptor"] = {"id": hit[0]["id"], "efi_type": hit[0]["efi_type"],
                                  "efi_type_name": hit[0]["efi_type_name"],
                                  "attr": hit[0]["attr"], "range": hit[0]["range"]}
            if not _contains(hit[0]["range"], declared):
                disp["warnings"].append(
                    "declared fb_bytes extent spills outside the owning "
                    "descriptor; exact consumer extent is inside, E6 "
                    "framebuffer withheld until ruled")
            status = "RECONCILED-UNPROVEN"
    # cross-source conflicts: probe image / initrd / non-splash reserved
    def is_splash(r):
        return r["kind"] == "fdt-reserved" and (
            "splash" in (r.get("name") or "").lower()
            or r.get("label") == "cont_splash_region")
    for r in rows:
        if r is row or not r.get("range") or r["kind"] in (
                "efi-descriptor", "fdt-memory", "fdt-memreserve"):
            continue
        if _overlaps(r["range"], exact) and not is_splash(r):
            disp["conflicts"].append(f"exact FB extent overlaps {r['id']} ({r['kind']})")
    disp["in_fdt_memory"] = any(r["kind"] == "fdt-memory" and _contains(r["range"], exact)
                                for r in rows if r.get("range"))
    disp["in_memreserve"] = any(r["kind"] == "fdt-memreserve" and _contains(r["range"], exact)
                                for r in rows if r.get("range"))
    spl = [r for r in rows if is_splash(r)]
    if not spl:
        disp["splash"] = {"present": False, "tail_reclaim": "ineligible: no splash reg"}
    else:
        containing = [r for r in spl if _contains(r["range"], exact)]
        reserved = isinstance(disp["descriptor"], dict) and disp["descriptor"]["efi_type"] == 0
        ok = len(containing) == 1 and reserved and status == "RECONCILED-UNPROVEN"
        disp["splash"] = {
            "present": True, "regs": [r["id"] for r in spl],
            "fully_contains_fb": [r["id"] for r in containing],
            "partial_overlap": [r["id"] for r in spl
                                if _overlaps(r["range"], exact) and r not in containing],
            "tail_reclaim": (f"conditions-met-per-1432C-table (keep max(FB,24MiB)="
                             f"{max(exact['size'], 24 << 20)} B); consumer source "
                             "not re-read, nothing released here") if ok else
                            "ineligible (stops tail reclaim only, not BootVideo/D1)"}
    if disp["conflicts"] and status == "RECONCILED-UNPROVEN":
        status = "UNPROVEN-CROSS-SOURCE-CONFLICT"
    out["memory_ledger"]["status"] = status
    out["overall"] = status
    if status == "RECONCILED-UNPROVEN" and not disp["warnings"]:
        out["e6_framebuffer"] = [m["fb_base"], m["fb_bytes"]]
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(json.load(sys.stdin)), indent=1, sort_keys=True))
