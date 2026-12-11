#!/usr/bin/env python3
"""Host-side validator for proposed Tier-A UFS geometry probe lines (offline design).

Consumes the existing v2.1 BLOCKIO/B lines verbatim plus additive UG lines.
No device access. It never nominates a main LUN, never fills a missing
field, and treats firmware-presented geometry as firmware geometry only --
not as UFS-native descriptor truth.
"""
import re

U64 = 1 << 64
MAX_HANDLES, MAX_NODES, MAX_PATH_BYTES = 256, 32, 1024
REV2, REV3 = 0x00020001, 0x0002001F  # UEFI BlockIo revision gates

RX = {
 "hdr": re.compile(r"^BLOCKIO handles status=0x([0-9a-f]+) count=(\d+) \(geometry only, no content read\)$"),
 "b_id": re.compile(r"^B (\d+) id=(\d+) rev=0x([0-9a-f]+) present=(\d+) removable=(\d+) logical=(\d+) readonly=(\d+)$"),
 "b_geo": re.compile(r"^B (\d+) block=(\d+) last=(\d+) bytes=(\d+) ioalign=(\d+)$"),
 "b_nomedia": re.compile(r"^B (\d+) no-media$"),
 "ug_start": re.compile(r"^UFSGEO start handles=(\d+) tier=A$"),
 "ug_media": re.compile(r"^UG (\d+) media writecaching=([01]) lowest_aligned=(\d+|na) logical_per_physical=(\d+|na) optimal_granularity=(\d+|na)$"),
 "ug_path": re.compile(r"^UG (\d+) path nodes=(\d+) bytes=(\d+) truncated=([01])$"),
 "ug_path_absent": re.compile(r"^UG (\d+) path absent$"),
 "ug_node": re.compile(r"^UG (\d+) node (\d+) type=(\d+) sub=(\d+) len=(\d+)$"),
 "ug_id": re.compile(r"^UG (\d+) (ufs|scsi) pun=(\d+) lun=(\d+)$"),
 "ug_proto": re.compile(r"^UG (\d+) proto blockio2=([01]) diskio=([01]) partinfo=([01]) sfs=([01]) diskinfo=([01])$"),
 "ug_end": re.compile(r"^UFSGEO end identified=(\d+) physical=(\d+) logical=(\d+)$"),
}

def _na(v): return None if v == "na" else int(v)

def validate(lines):
    errors, handles, count, ug_handles, end = [], {}, None, None, None
    def err(m): errors.append(m)
    def h(i): return handles.setdefault(i, {"index": i, "nodes": {}})
    for ln in lines:
        ln = ln.rstrip("\n")
        for k, rx in RX.items():
            m = rx.match(ln)
            if not m: continue
            g = m.groups()
            if k == "hdr":
                if count is not None: err("duplicate BLOCKIO header")
                count = int(g[1])
            elif k == "ug_start": ug_handles = int(g[0])
            elif k == "ug_end":
                if end is not None: err("duplicate UFSGEO end")
                end = tuple(int(x) for x in g)
            elif k == "b_nomedia":
                d = h(int(g[0]))
                if "id" in d or d.get("no_media"): err(f"B {g[0]}: duplicate/conflicting media")
                d["no_media"] = True
            elif k == "b_id":
                d = h(int(g[0]))
                if "id" in d or d.get("no_media"): err(f"B {g[0]}: duplicate/conflicting media")
                d.update(id=int(g[1]), rev=int(g[2],16), present=int(g[3]),
                         removable=int(g[4]), logical=int(g[5]), readonly=int(g[6]))
            elif k == "b_geo":
                d = h(int(g[0]))
                if "block" in d: err(f"B {g[0]}: duplicate geometry")
                d.update(block=int(g[1]), last=int(g[2]), bytes=int(g[3]), ioalign=int(g[4]))
            elif k == "ug_media":
                d = h(int(g[0]))
                if "ug_media" in d: err(f"UG {g[0]}: duplicate media")
                d["ug_media"] = dict(writecaching=int(g[1]), lowest_aligned=_na(g[2]),
                    logical_per_physical=_na(g[3]), optimal_granularity=_na(g[4]))
            elif k in ("ug_path", "ug_path_absent"):
                d = h(int(g[0]))
                if "path" in d: err(f"UG {g[0]}: duplicate path")
                d["path"] = None if k == "ug_path_absent" else dict(
                    nodes=int(g[1]), bytes=int(g[2]), truncated=int(g[3]))
            elif k == "ug_node":
                d = h(int(g[0])); j = int(g[1])
                if j in d["nodes"]: err(f"UG {g[0]}: duplicate node {j}")
                d["nodes"][j] = dict(type=int(g[2]), sub=int(g[3]), len=int(g[4]))
            elif k == "ug_id":
                d = h(int(g[0]))
                if "identity" in d: err(f"UG {g[0]}: duplicate identity")
                d["identity"] = dict(kind=g[1], pun=int(g[2]), lun=int(g[3]))
            elif k == "ug_proto":
                d = h(int(g[0]))
                if "proto" in d: err(f"UG {g[0]}: duplicate proto")
                d["proto"] = dict(zip(("blockio2","diskio","partinfo","sfs","diskinfo"),
                                      (int(x) for x in g[1:])))
            break
        else:
            if ln.startswith(("UG ", "UFSGEO")): err(f"unparsed geometry line: {ln!r}")

    missing = []
    if count is None: err("missing BLOCKIO header"); count = 0
    if ug_handles is None: err("missing UFSGEO start")
    elif ug_handles != count: err(f"UFSGEO handles={ug_handles} != BLOCKIO count={count}")
    if end is None: err("missing UFSGEO end")
    if count > MAX_HANDLES: err(f"handle count {count} > cap {MAX_HANDLES}")
    if sorted(handles) != list(range(count)):
        err(f"handle indices {sorted(handles)} != 0..{count-1} (missing/extra handle)")

    seen_lun = {}
    for i in sorted(handles):
        d = handles[i]
        if d.get("no_media"):
            if any(x in d for x in ("block","ug_media")): err(f"B {i}: no-media with geometry")
            continue
        for f in ("id","block","ug_media","proto"):
            if f not in d: err(f"B {i}: missing field group {f}")
        if "path" not in d: err(f"B {i}: missing path line (absent must be explicit)")
        if "block" not in d or "id" not in d: continue
        for f in ("present","removable","logical","readonly"):
            if d[f] not in (0,1): err(f"B {i}: {f}={d[f]} not boolean")
        b, last = d["block"], d["last"]
        if b == 0 or b & (b-1) or not 512 <= b <= 1<<20:
            err(f"B {i}: block={b} not power-of-two in [512,1MiB] sanity bound")
        if last >= U64 - 1: err(f"B {i}: last+1 overflows u64")
        elif (last+1) * b >= U64: err(f"B {i}: capacity bytes overflow u64")
        elif d["bytes"] != (last+1) * b:
            err(f"B {i}: bytes={d['bytes']} != (last+1)*block={(last+1)*b}")
        if d["ioalign"] and (d["ioalign"] & (d["ioalign"]-1)):
            err(f"B {i}: ioalign={d['ioalign']} not 0/power-of-two")
        um = d.get("ug_media", {})
        if um:
            # Revision gates: fields beyond the declared revision must be na,
            # because the probe must not read past the firmware struct.
            if d["rev"] < REV2 and (um["lowest_aligned"] is not None or um["logical_per_physical"] is not None):
                err(f"B {i}: rev2 fields present below REV2")
            if d["rev"] < REV3 and um["optimal_granularity"] is not None:
                err(f"B {i}: optimal_granularity present below REV3")
            if d["rev"] >= REV2 and (um["lowest_aligned"] is None or um["logical_per_physical"] is None):
                err(f"B {i}: rev2 fields na despite rev>=REV2")
            if d["rev"] >= REV3 and um["optimal_granularity"] is None:
                err(f"B {i}: optimal_granularity na despite rev>=REV3")
            if um["lowest_aligned"] is not None and um["lowest_aligned"] > last:
                err(f"B {i}: lowest_aligned > last")
            if um["logical_per_physical"] == 0: err(f"B {i}: logical_per_physical=0")
            if um["optimal_granularity"] == 0:
                missing.append(f"B{i}:optimal_granularity=0 (no usable granularity)")
            if (um["optimal_granularity"] or 0) * b >= U64:
                err(f"B {i}: granularity bytes overflow u64")
        p = d.get("path")
        if p is not None:
            if p["nodes"] > MAX_NODES or p["bytes"] > MAX_PATH_BYTES:
                err(f"B {i}: path over caps nodes={p['nodes']} bytes={p['bytes']}")
            if sorted(d["nodes"]) != list(range(p["nodes"])):
                err(f"B {i}: node indices != declared nodes={p['nodes']}")
            if sum(n["len"] for n in d["nodes"].values()) != p["bytes"]:
                err(f"B {i}: node lengths do not sum to path bytes")
            for j, n in d["nodes"].items():
                if n["len"] < 4: err(f"B {i} node {j}: len<4")
                if n["type"] > 255 or n["sub"] > 255: err(f"B {i} node {j}: type/sub > u8")
            if not p["truncated"] and d["nodes"]:
                t = d["nodes"][max(d["nodes"])]
                if not (t["type"] == 0x7F and t["sub"] == 0xFF and t["len"] == 4):
                    err(f"B {i}: untruncated path lacks 7F/FF/4 end node")
            if p["truncated"]: missing.append(f"B{i}:path truncated")
        ident = d.get("identity")
        if ident:
            want = (3, 25, 6) if ident["kind"] == "ufs" else (3, 2, 8)
            if not any((n["type"],n["sub"],n["len"]) == want for n in d["nodes"].values()):
                err(f"B {i}: {ident['kind']} identity without exact {want} node")
            lim = 255 if ident["kind"] == "ufs" else 65535
            if ident["pun"] > lim or ident["lun"] > lim: err(f"B {i}: pun/lun over field width")
            if d["logical"] == 0 and d["present"] == 1:
                key = (ident["kind"], ident["pun"], ident["lun"])
                if key in seen_lun: err(f"duplicate physical identity {key}: B{seen_lun[key]} and B{i}")
                seen_lun[key] = i

    phys = [d for d in handles.values() if d.get("present")==1 and d.get("logical")==0]
    logi = [d for d in handles.values() if d.get("present")==1 and d.get("logical")==1]
    ident_phys = [d for d in phys if "identity" in d]
    if end is not None and end != (len(ident_phys), len(phys), len(logi)):
        err(f"UFSGEO end {end} != computed (identified={len(ident_phys)},physical={len(phys)},logical={len(logi)})")

    # Hard missing gates: Tier A can never close these by itself.
    if not ident_phys: missing.append("no identified physical LUN (UFS/SCSI node absent)")
    missing += [
        "main-LUN adjudication (never auto-pick largest/first)",
        "UFS-native descriptors: native LBA size/count may differ from firmware presentation",
        "max transfer (host PRDT/queue + device limits; granularity/ioalign are not a maximum)",
        "disk model/serial (device command, Tier B; serial not to be collected)",
        "partition names/starting LBAs (GPT-derived, Tier B)",
        "SMMU handover + clocks/power + PHY (existing hard gates, untouched by geometry)",
    ]
    return {"valid": not errors, "errors": errors, "missing": missing,
            "handles": [handles[i] for i in sorted(handles)],
            "provider_ready": False}  # geometry alone is never provider-ready
