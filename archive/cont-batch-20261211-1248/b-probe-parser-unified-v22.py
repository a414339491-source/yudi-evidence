#!/usr/bin/env python3
"""Host-side parser for yudi read-only probe v2/v2.1/v2.2 output (unified B, 2026-12-11).

UNIFIED: g-probe-parser-v22.py (sha256 efcac4d2...262f9d, Tier-A UFSGEO)
+ the F-batch IMAGE containment cross-check from
f-probe-parser-v21-image-xcheck.py (sha256 e635992a...a13e1), which v2.2
did NOT contain (verified by grep/diff 2026-12-11). Both originals and
probe_parser_v21.py are unmodified in place. The containment rule is
unchanged from F, including its explicit residual gaps and the
real-firmware false-reject caveat at the check site: offline mechanism
only, applicability to a real loader layout is UNVERIFIED (DO NOT BOOT).
---- G docstring follows ----

ISOLATED COPY of probe_parser_v21.py (sha256 ad258302...7046f6, unmodified in
place) + Tier-A UFSGEO line types and the d-ufs-geometry.py validator embedded
below (validate_ufs_geometry), with these explicit, evidence-based adaptations
-- the D original is unchanged and its 20/20 still stand on its own terms:
 1. logical_per_physical=0 is MISSING, not a whole-log error. QEMU/AAVMF
   实跑 (g-qemu-section.txt): EDK2 ScsiDisk+Partition report rev=0x2001f with
    logical_per_physical=0 and optimal_granularity=0; D would reject a real
    firmware log outright. 0 means "firmware did not fill it", same class as
    granularity=0 which D already treated as missing.
 2. present=0 media: bytes must be 0; block-size/capacity/lowest_aligned
    sanity skipped (D compared bytes=0 against (last+1)*block and would
    error on any empty removable slot). Revision gates still enforced.
 3. no-media handles: probe still emits path+proto; both required and the
    path is validated (D skipped the handle entirely).
 4. >1 exact UFS/SCSI nodes in one path: ambiguous => missing, and an
    identity line claiming one of them is an error (probe emits none).
 5. Version/ordering gates in the parser proper: v2.2 UEFI logs must carry
    UFSGEO start+end after BLOCKIO and before [map/start]; UFSGEO under a
    v2/v2.1 banner is an error; v2/v2.1 logs without it still parse, with
    ufs_geometry="missing". BLOCKIO status!=0 => geometry missing, not
    validated against a count firmware never honoured.
provider_ready stays False always; no main LUN is ever nominated; firmware
geometry is never relabelled UFS-native. FNV is transcription check, not
authentication (c-report limitation stands).
---- original v2.1 docstring follows ----
Host-side parser for yudi read-only probe v2/v2.1 output (2026-12-11 batch2).

Parses exactly the line formats emitted by
archive/probe-v2-20261211/yudi-probe-v2.c (every emitf branch),
verifies the probe's own lines_before + FNV-1a/32 check line, cross-checks
derived values (memory-map sums, BlockIO bytes, CNTVCT delta, register
bitfields, GOP BltOnly, TABLE/FDT consistency), and emits structured JSON
plus a human summary.

Strictness contract: unknown/malformed lines inside the probe section,
missing required sections, truncation, duplicate singleton lines, and any
checksum/count/cross-check mismatch are explicit errors (valid=false,
exit 1, errors on stderr and in JSON). Nothing is silently skipped inside
[probe-v2/start]..[probe-v2/end]; firmware noise outside the section is
counted, not parsed. Page-pause lines are uncounted by the probe and are
excluded from the checksum exactly as the probe does.

Evidence feed: JSON carries `evidence` (F1-F9 per board-e6-official,
E1-E7 per board-entry-build) and `e6_runtime_contract_v1` (field names of
board-e6-20261211/e6_check.py --runtime) and `adt_backfill`. Probe v2 by
design cannot supply several fields (reserved-memory nodes, FDT base,
initrd cells, ABL load range, chip identity); those are the string
"missing" with a reason, never a guessed value. A QEMU/host-test run is
labelled as such and must not be filed as real-device evidence (F9).

Stdlib only. Read-only: reads a log file, writes only requested outputs.
DO NOT BOOT; this tool never touches a device or an image.
"""
import argparse, json, re, sys
from pathlib import Path

MISSING = "missing"
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
PAGE = "-- page: press any key (auto in 10s) --"

def fnv1a32(lines):
    h = 2166136261
    for l in lines:
        for b in (l + "\n").encode():
            h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h

def hx(s): return int(s, 16)

# Every emitf format in yudi-probe-v2.c, anchored.
P = {
 "start":      re.compile(r"^\[probe-v2/start\] (.+)$"),
 "firmware":   re.compile(r"^firmware_rev=0x([0-9a-f]+) config_tables=(\d+)$"),
 "mrs_try":    re.compile(r"^MRS try (CurrentEL|MPIDR_EL1|MIDR_EL1|CNTFRQ_EL0|CNTVCT_EL0)$"),
 "currentel":  re.compile(r"^CPU CurrentEL=0x([0-9a-f]+) EL=(\d+)$"),
 "mpidr":      re.compile(r"^CPU MPIDR_EL1=0x([0-9a-f]+) aff0=(\d+) aff1=(\d+) aff2=(\d+) aff3=(\d+) MT=(\d+) U=(\d+)$"),
 "midr":       re.compile(r"^CPU MIDR_EL1=0x([0-9a-f]+) impl=0x([0-9a-f]+) part=0x([0-9a-f]+) variant=(\d+) rev=(\d+)$"),
 "cntfrq":     re.compile(r"^CPU CNTFRQ_EL0=(\d+)$"),
 "cntvct":     re.compile(r"^CPU CNTVCT t0=(\d+) t1=(\d+) delta_100ms=(\d+)$"),
 "mrs_skip":   re.compile(r"^CPU MRS skipped: not aarch64 build$"),
 "mp":         re.compile(r"^MP GetNumberOfProcessors status=0x([0-9a-f]+) total=(\d+) enabled=(\d+)$"),
 "mp_absent":  re.compile(r"^MP protocol absent$"),
 "gop":        re.compile(r"^GOP (\d+)x(\d+) stride_px=(\d+) format=(\d+)( BltOnly)?$"),
 "gop_fb":     re.compile(r"^GOP fb_base=0x([0-9a-f]+) fb_bytes=(\d+)$"),
 "gop_absent": re.compile(r"^GOP absent$"),
 "table":      re.compile(r"^TABLE FDT (present|absent) ACPI2 (present|absent)$"),
 "fdt_absent": re.compile(r"^FDT absent$"),
 "fdt_magic":  re.compile(r"^FDT bad-magic 0x([0-9a-f]+)$"),
 "fdt_head":   re.compile(r"^FDT total=(\d+) ver=(\d+) struct_off=(\d+) struct_sz=(\d+) strings_off=(\d+) strings_sz=(\d+)$"),
 "fdt_bounds": re.compile(r"^FDT bounds FAIL, not walked$"),
 "fdt_model":  re.compile(r"^FDT model (.*)$"),
 "fdt_compat": re.compile(r"^FDT compatible\[0\] (.*)$"),
 "fdt_ac":     re.compile(r"^FDT #address-cells=(\d+)$"),
 "fdt_sc":     re.compile(r"^FDT #size-cells=(\d+)$"),
 "fdt_bootargs": re.compile(r"^FDT chosen/bootargs present len=(\d+) \(content withheld\)$"),
 "fdt_psci_c": re.compile(r"^FDT psci/compatible\[0\] (.*)$"),
 "fdt_psci_m": re.compile(r"^FDT psci/method (.*)$"),
 "fdt_reglen": re.compile(r"^FDT (memory(?:@\S+)?) reg_len=(\d+)$"),
 "fdt_memreg": re.compile(r"^FDT mem-reg base=0x([0-9a-f]+) size=0x([0-9a-f]+)$"),
 "fdt_memreg_unparsed": re.compile(r"^FDT mem-reg unparsed \(cells (\d+)/(\d+)\)$"),
 "fdt_walk":   re.compile(r"^FDT walk nodes=(\d+) cpu_nodes=(\d+) cpu_enable_method=(\d+) memory_nodes=(\d+) psci_nodes=(\d+) (ok|TRUNCATED/BAD)$"),
 "fdt_base":   re.compile(r"^FDT base=0x([0-9a-f]+)$"),
 "fdt_base_host": re.compile(r"^FDT base unavailable-host$"),
 "fdt_bootcpu": re.compile(r"^FDT boot_cpuid_phys=0x([0-9a-f]+)$"),
 "fdt_memrsv": re.compile(r"^FDT memrsv base=0x([0-9a-f]+) size=0x([0-9a-f]+)$"),
 "fdt_memrsv_trunc": re.compile(r"^FDT memrsv truncated cap=(\d+)$"),
 "fdt_rsv_node": re.compile(r"^FDT rsv-node (\d+) (\S+)$"),
 "fdt_rsv_reg": re.compile(r"^FDT rsv (\d+) (reg|alloc) base=0x([0-9a-f]+) size=0x([0-9a-f]+)$"),
 "fdt_rsv_flag": re.compile(r"^FDT rsv (\d+) flag (no-map|reusable)$"),
 "fdt_rsv_val": re.compile(r"^FDT rsv (\d+) (size|alignment)=0x([0-9a-f]+)$"),
 "fdt_rsv_str": re.compile(r"^FDT rsv (\d+) (label|status|compatible0) (\S+)$"),
 "fdt_initrd": re.compile(r"^FDT chosen initrd-(start|end)=0x([0-9a-f]+)$"),
 "fdt_cpu_reg": re.compile(r"^FDT cpu-reg (\S+) len=(\d+) v0=0x([0-9a-f]+) v1=0x([0-9a-f]+)$"),
 "fdt_mem_attr": re.compile(r"^FDT mem-attr (ddr_manufacturer_id|ddr_device_type|ddr_size)=0x([0-9a-f]+)$"),
 "fdt_memreg_trunc": re.compile(r"^FDT mem-reg truncated total_entries=(\d+)$"),
 "fdt_ext":    re.compile(r"^FDT ext rsv_nodes=(\d+) rsv_regs=(\d+) memrsv=(\d+) cpu_regs=(\d+) initrd=(both|partial|absent)$"),
 "image":      re.compile(r"^IMAGE base=0x([0-9a-f]+) size=(\d+) code_type=(\d+) data_type=(\d+)$"),
 "image_absent": re.compile(r"^IMAGE absent$"),
 "blockio":    re.compile(r"^BLOCKIO handles status=0x([0-9a-f]+) count=(\d+) \(geometry only, no content read\)$"),
 "b_nomedia":  re.compile(r"^B (\d+) no-media$"),
 "b_id":       re.compile(r"^B (\d+) id=(\d+) rev=0x([0-9a-f]+) present=(\d+) removable=(\d+) logical=(\d+) readonly=(\d+)$"),
 "b_geo":      re.compile(r"^B (\d+) block=(\d+) last=(\d+) bytes=(\d+) ioalign=(\d+)$"),
 "ug_start":   re.compile(r"^UFSGEO start handles=(\d+) tier=A$"),
 "ug_media":   re.compile(r"^UG (\d+) media writecaching=([01]) lowest_aligned=(\d+|na) logical_per_physical=(\d+|na) optimal_granularity=(\d+|na)$"),
 "ug_path":    re.compile(r"^UG (\d+) path nodes=(\d+) bytes=(\d+) truncated=([01])$"),
 "ug_path_absent": re.compile(r"^UG (\d+) path absent$"),
 "ug_node":    re.compile(r"^UG (\d+) node (\d+) type=(\d+) sub=(\d+) len=(\d+)$"),
 "ug_id":      re.compile(r"^UG (\d+) (ufs|scsi) pun=(\d+) lun=(\d+)$"),
 "ug_proto":   re.compile(r"^UG (\d+) proto blockio2=([01]) diskio=([01]) partinfo=([01]) sfs=([01]) diskinfo=([01])$"),
 "ug_end":     re.compile(r"^UFSGEO end identified=(\d+) physical=(\d+) logical=(\d+)$"),
 "map_start":  re.compile(r"^\[map/start\] status=0x([0-9a-f]+) bytes=(\d+) desc_sz=(\d+) desc_ver=(\d+)$"),
 "map_m":      re.compile(r"^M type=(\d+) start=0x([0-9a-f]+) pages=(\d+) attr=0x([0-9a-f]+)$"),
 "map_end":    re.compile(r"^\[map/end\] entries=(\d+) conventional_pages=(\d+) largest_conventional_pages=(\d+)$"),
 "map_unavail": re.compile(r"^\[map/end\] unavailable$"),
 "host_no_dtb": re.compile(r"^host: cannot open dtb$"),
 "check":      re.compile(r"^\[probe-v2/check\] lines_before=(\d+) fnv1a32=0x([0-9a-f]+)$"),
 "end":        re.compile(r"^\[probe-v2/end\]$"),
}

# ---- Tier-A UFSGEO validator (d-ufs-geometry.py embedded; adaptations in header) ----
U64 = 1 << 64
MAX_HANDLES, MAX_NODES, MAX_PATH_BYTES = 256, 32, 1024
REV2, REV3 = 0x00020001, 0x0002001F  # UEFI BlockIo revision gates

UG_RX = {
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

def _ug_check_path(i, d, err, missing):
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

def validate_ufs_geometry(lines):
    errors, handles, count, ug_handles, end = [], {}, None, None, None
    def err(m): errors.append(m)
    def h(i): return handles.setdefault(i, {"index": i, "nodes": {}})
    for ln in lines:
        ln = ln.rstrip("\n")
        for k, rx in UG_RX.items():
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
            if "path" not in d: err(f"B {i}: missing path line (absent must be explicit)")
            if "proto" not in d: err(f"B {i}: missing field group proto")
            _ug_check_path(i, d, err, missing)
            continue
        for f in ("id","block","ug_media","proto"):
            if f not in d: err(f"B {i}: missing field group {f}")
        if "path" not in d: err(f"B {i}: missing path line (absent must be explicit)")
        if "block" not in d or "id" not in d: continue
        for f in ("present","removable","logical","readonly"):
            if d[f] not in (0,1): err(f"B {i}: {f}={d[f]} not boolean")
        b, last = d["block"], d["last"]
        if d["present"] == 0:
            if d["bytes"] != 0: err(f"B {i}: present=0 but bytes={d['bytes']}")
            missing.append(f"B{i}: media not present, no geometry")
        else:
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
            if d["present"] and um["lowest_aligned"] is not None and um["lowest_aligned"] > last:
                err(f"B {i}: lowest_aligned > last")
            if um["logical_per_physical"] == 0:
                missing.append(f"B{i}:logical_per_physical=0 (firmware did not fill it; EDK2 ScsiDisk does this)")
            if um["optimal_granularity"] == 0:
                missing.append(f"B{i}:optimal_granularity=0 (no usable granularity)")
            if (um["optimal_granularity"] or 0) * b >= U64:
                err(f"B {i}: granularity bytes overflow u64")
        _ug_check_path(i, d, err, missing)
        ident = d.get("identity")
        _id_nodes = [n for n in d["nodes"].values()
                     if (n["type"],n["sub"],n["len"]) in ((3,25,6),(3,2,8))]
        if len(_id_nodes) > 1:
            missing.append(f"B{i}: {len(_id_nodes)} exact UFS/SCSI nodes, identity ambiguous")
            if ident: err(f"B {i}: identity claimed despite {len(_id_nodes)} identity nodes")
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

class Parser:
    def __init__(self, text, meta):
        self.errors, self.meta = [], meta
        raw = [ANSI.sub("", l).rstrip("\r") for l in text.split("\n")]
        starts = [i for i, l in enumerate(raw) if l.startswith("[probe-v2/start]")]
        if not starts:
            self.errors.append("no [probe-v2/start] line found")
            self.section, self.outside = [], len(raw)
            return
        if len(starts) > 1:
            self.errors.append(f"{len(starts)} [probe-v2/start] lines; parsing the first only is refused as ambiguous")
        s = starts[0]
        ends = [i for i in range(s, len(raw)) if raw[i] == "[probe-v2/end]"]
        e = ends[0] if ends else len(raw) - 1
        while e > s and raw[e] == "" and not ends:
            e -= 1
        self.section = raw[s:e + 1]
        self.outside = len(raw) - len(self.section)
        self.has_end = bool(ends)

    def err(self, msg): self.errors.append(msg)

    def parse(self):
        d = {"schema": "yudi-probe-v2-parsed/1", "mode": MISSING,
             "firmware": MISSING, "cpu": {}, "mp_services": MISSING,
             "gop": MISSING, "tables": MISSING, "fdt_summaries": [],
             "blockio": MISSING, "memory_map": MISSING, "check": MISSING, "image": MISSING,
             "ufs_geometry": MISSING}
        seen = set(); fdt = None; blocks = {}; map_entries = []
        page_lines = 0; check_idx = None; counted = []; self._ug_pos = {}

        def once(key, ln):
            if key in seen: self.err(f"line {ln}: duplicate {key} line")
            seen.add(key)

        for ln, line in enumerate(self.section, 1):
            if line == PAGE:
                page_lines += 1; continue
            if check_idx is None and not line.startswith("[probe-v2/check]"):
                counted.append(line)
            m = {k: p.match(line) for k, p in P.items()}
            hit = [k for k, v in m.items() if v]
            if not hit:
                self.err(f"line {ln}: malformed/unknown line inside probe section: {line!r}")
                continue
            k, g = hit[0], m[hit[0]].groups()
            if k == "start":
                once(k, ln); d["start_banner"] = g[0]
                d["mode"] = "host-test" if g[0].startswith("HOST-TEST") else "uefi"
                d["probe_version"] = "2.2" if "v2.2" in g[0] else "2.1" if "v2.1" in g[0] else "2"
            elif k == "firmware":
                once(k, ln); d["firmware"] = {"firmware_rev": hx(g[0]), "config_tables": int(g[1])}
            elif k == "mrs_try":
                d["cpu"].setdefault("mrs_try", []).append(g[0])
            elif k == "currentel":
                once(k, ln); v = hx(g[0]); d["cpu"]["CurrentEL"] = v; d["cpu"]["EL"] = int(g[1])
                if ((v >> 2) & 3) != int(g[1]): self.err(f"line {ln}: EL={g[1]} != (CurrentEL>>2)&3={(v>>2)&3}")
            elif k == "mpidr":
                once(k, ln); v = hx(g[0])
                want = [v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF, (v >> 32) & 0xFF, (v >> 24) & 1, (v >> 30) & 1]
                got = [int(x) for x in g[1:]]
                d["cpu"].update(MPIDR_EL1=v, aff0=got[0], aff1=got[1], aff2=got[2], aff3=got[3], MT=got[4], U=got[5])
                if want != got: self.err(f"line {ln}: MPIDR bitfields {got} != recomputed {want}")
            elif k == "midr":
                once(k, ln); v = hx(g[0])
                want = [(v >> 24) & 0xFF, (v >> 4) & 0xFFF, (v >> 20) & 0xF, v & 0xF]
                got = [hx(g[1]), hx(g[2]), int(g[3]), int(g[4])]
                d["cpu"].update(MIDR_EL1=v, impl=got[0], part=got[1], variant=got[2], rev=got[3])
                if want != got: self.err(f"line {ln}: MIDR bitfields {got} != recomputed {want}")
            elif k == "cntfrq":
                once(k, ln); d["cpu"]["CNTFRQ_EL0"] = int(g[0])
            elif k == "cntvct":
                once(k, ln); t0, t1, dl = map(int, g)
                d["cpu"]["CNTVCT"] = {"t0": t0, "t1": t1, "delta_100ms": dl}
                if (t1 - t0) % (1 << 64) != dl: self.err(f"line {ln}: CNTVCT delta_100ms={dl} != t1-t0={t1-t0}")
            elif k == "mrs_skip":
                once(k, ln); d["cpu"]["mrs_skipped"] = True
            elif k == "mp":
                once("mp", ln); d["mp_services"] = {"present": True, "status": hx(g[0]),
                                                    "total": int(g[1]), "enabled": int(g[2])}
            elif k == "mp_absent":
                once("mp", ln); d["mp_services"] = {"present": False}
            elif k == "gop":
                once(k, ln)
                d["gop"] = {"present": True, "width": int(g[0]), "height": int(g[1]),
                            "stride_px": int(g[2]), "format": int(g[3]), "blt_only": bool(g[4])}
                if bool(g[4]) != (int(g[3]) == 3): self.err(f"line {ln}: BltOnly marker inconsistent with format={g[3]}")
            elif k == "gop_fb":
                once(k, ln)
                if not isinstance(d["gop"], dict) or not d["gop"].get("present"):
                    self.err(f"line {ln}: GOP fb line without preceding GOP mode line"); d["gop"] = {"present": True}
                d["gop"].update(fb_base=hx(g[0]), fb_bytes=int(g[1]))
            elif k == "gop_absent":
                once("gop", ln); d["gop"] = {"present": False}
            elif k == "table":
                once(k, ln); d["tables"] = {"FDT": g[0], "ACPI2": g[1]}
            elif k in ("fdt_absent", "fdt_magic", "fdt_head"):
                fdt = {"memory_regs": []}; d["fdt_summaries"].append(fdt)
                if k == "fdt_absent": fdt["present"] = False
                elif k == "fdt_magic": fdt.update(present=True, bad_magic=hx(g[0]))
                else:
                    fdt["present"] = True
                    fdt.update(zip(("total", "ver", "struct_off", "struct_sz", "strings_off", "strings_sz"),
                                   map(int, g)))
            elif k.startswith("fdt_"):
                if fdt is None:
                    self.err(f"line {ln}: {k} line before any FDT summary start"); continue
                if k == "fdt_bounds": fdt["bounds"] = "FAIL, not walked"
                elif k == "fdt_model": fdt["model"] = g[0]
                elif k == "fdt_compat": fdt["compatible0"] = g[0]
                elif k == "fdt_ac": fdt["address_cells"] = int(g[0])
                elif k == "fdt_sc": fdt["size_cells"] = int(g[0])
                elif k == "fdt_bootargs": fdt["chosen_bootargs_len"] = int(g[0])  # content withheld by probe
                elif k == "fdt_psci_c": fdt["psci_compatible0"] = g[0]
                elif k == "fdt_psci_m": fdt["psci_method"] = g[0]
                elif k == "fdt_reglen": fdt.setdefault("memory_nodes_reg", []).append(
                    {"node": g[0], "reg_len": int(g[1])})
                elif k == "fdt_memreg": fdt["memory_regs"].append({"base": hx(g[0]), "size": hx(g[1])})
                elif k == "fdt_memreg_unparsed": fdt["mem_reg_unparsed_cells"] = [int(g[0]), int(g[1])]
                elif k == "fdt_base": fdt["base"] = hx(g[0])
                elif k == "fdt_base_host": fdt["base"] = MISSING
                elif k == "fdt_bootcpu": fdt["boot_cpuid_phys"] = hx(g[0])
                elif k == "fdt_memrsv": fdt.setdefault("memreserve", []).append({"base": hx(g[0]), "size": hx(g[1])})
                elif k == "fdt_memrsv_trunc": fdt["memreserve_truncated_cap"] = int(g[0]); self.err(f"line {ln}: memreserve truncated at cap {g[0]}; list incomplete")
                elif k == "fdt_rsv_node":
                    nodes = fdt.setdefault("reserved_nodes", [])
                    if int(g[0]) != len(nodes): self.err(f"line {ln}: rsv-node index {g[0]} != expected {len(nodes)}")
                    nodes.append({"index": int(g[0]), "name": g[1], "reg": [], "alloc": [], "flags": []})
                elif k in ("fdt_rsv_reg", "fdt_rsv_flag", "fdt_rsv_val", "fdt_rsv_str"):
                    nodes = fdt.get("reserved_nodes", []); i = int(g[0])
                    if i >= len(nodes): self.err(f"line {ln}: rsv {i} line without rsv-node"); continue
                    if k == "fdt_rsv_reg": nodes[i][g[1]].append({"base": hx(g[2]), "size": hx(g[3])})
                    elif k == "fdt_rsv_flag": nodes[i]["flags"].append(g[1])
                    elif k == "fdt_rsv_val": nodes[i][g[1]] = hx(g[2])
                    else: nodes[i][g[1]] = g[2]
                elif k == "fdt_initrd": fdt.setdefault("initrd", {})[g[0]] = hx(g[1])
                elif k == "fdt_cpu_reg": fdt.setdefault("cpu_regs", []).append(
                    {"node": g[0], "len": int(g[1]), "v0": hx(g[2]), "v1": hx(g[3])})
                elif k == "fdt_mem_attr": fdt.setdefault("memory_attrs", {})[g[0]] = hx(g[1])
                elif k == "fdt_memreg_trunc": fdt["mem_reg_total_entries"] = int(g[0]); self.err(f"line {ln}: mem-reg truncated (total {g[0]}); F1 incomplete")
                elif k == "fdt_ext":
                    fdt["ext"] = dict(zip(("rsv_nodes", "rsv_regs", "memrsv", "cpu_regs"), map(int, g[:4])), initrd=g[4])
                    nodes = fdt.get("reserved_nodes", [])
                    got = (len(nodes), sum(len(x["reg"]) for x in nodes),
                           len(fdt.get("memreserve", [])), len(fdt.get("cpu_regs", [])))
                    if got != tuple(map(int, g[:4])):
                        self.err(f"line {ln}: FDT ext counts {tuple(map(int,g[:4]))} != parsed {got}")
                    ir = fdt.get("initrd", {})
                    want = "both" if len(ir) == 2 else "partial" if ir else "absent"
                    if g[4] != want: self.err(f"line {ln}: FDT ext initrd={g[4]} != parsed {want}")
                    if len(ir) == 2 and ir["end"] < ir["start"]:
                        self.err(f"line {ln}: initrd end 0x{ir['end']:x} < start 0x{ir['start']:x}")
                elif k == "fdt_walk":
                    fdt["walk"] = dict(zip(("nodes", "cpu_nodes", "cpu_enable_method",
                                            "memory_nodes", "psci_nodes"), map(int, g[:5])), result=g[5])
                    if g[5] != "ok": self.err(f"line {ln}: FDT walk reported {g[5]}")
            elif k == "image":
                once("image", ln); d["image"] = {"base": hx(g[0]), "size": int(g[1]),
                                                 "code_type": int(g[2]), "data_type": int(g[3]),
                                                 "note": "this probe image only, not ABL/kernel range"}
            elif k == "image_absent":
                once("image", ln); d["image"] = {"present": False}
            elif k == "blockio":
                once(k, ln); self._ug_pos["blockio"] = [ln]; d["blockio"] = {"status": hx(g[0]), "count": int(g[1]),
                                             "geometry_only": True, "handles": []}
            elif k in ("b_nomedia", "b_id", "b_geo"):
                i = int(g[0]); b = blocks.setdefault(i, {"index": i})
                if k == "b_nomedia": b["no_media"] = True
                elif k == "b_id":
                    if "id" in b: self.err(f"line {ln}: duplicate BlockIO id line for handle {i}")
                    b.update(id=int(g[1]), rev=hx(g[2]), present=int(g[3]), removable=int(g[4]),
                             logical=int(g[5]), readonly=int(g[6]))
                else:
                    if "block" in b: self.err(f"line {ln}: duplicate BlockIO geometry line for handle {i}")
                    b.update(block=int(g[1]), last=int(g[2]), bytes=int(g[3]), ioalign=int(g[4]))
            elif k in ("ug_start","ug_media","ug_path","ug_path_absent","ug_node","ug_id","ug_proto","ug_end"):
                if k in ("ug_start","ug_end"): once(k, ln)
                self._ug_pos.setdefault(k, []).append(ln)
                seen.add("ufsgeo")
            elif k == "map_start":
                once(k, ln); self._ug_pos["map_start"] = [ln]; d["memory_map"] = {"status": hx(g[0]), "bytes": int(g[1]),
                                                "desc_sz": int(g[2]), "desc_ver": int(g[3]), "entries_list": map_entries}
            elif k == "map_m":
                if d["memory_map"] == MISSING: self.err(f"line {ln}: M line before [map/start]")
                map_entries.append({"type": int(g[0]), "start": hx(g[1]), "pages": int(g[2]), "attr": hx(g[3])})
            elif k == "map_end":
                once("map_end", ln)
                if d["memory_map"] == MISSING: self.err(f"line {ln}: [map/end] without [map/start]"); d["memory_map"] = {"entries_list": map_entries}
                d["memory_map"].update(entries=int(g[0]), conventional_pages=int(g[1]),
                                       largest_conventional_pages=int(g[2]))
            elif k == "map_unavail":
                once("map_end", ln)
                if isinstance(d["memory_map"], dict): d["memory_map"]["unavailable"] = True
                else: self.err(f"line {ln}: [map/end] unavailable without [map/start]")
            elif k == "host_no_dtb":
                self.err(f"line {ln}: probe host test could not open dtb")
            elif k == "check":
                once(k, ln); check_idx = ln
                d["check"] = {"lines_before": int(g[0]), "fnv1a32": hx(g[1])}
            elif k == "end":
                once(k, ln)

        d["page_lines"] = page_lines
        d["section_lines"] = len(self.section)
        d["lines_outside_section"] = self.outside
        if isinstance(d["blockio"], dict):
            d["blockio"]["handles"] = [blocks[i] for i in sorted(blocks)]
        elif blocks:
            self.err("BlockIO handle lines present without BLOCKIO header")
        self._validate(d, counted, check_idx, seen)
        d["fdt"] = d["fdt_summaries"][0] if d["fdt_summaries"] else MISSING
        d["evidence"] = self._evidence(d)
        d["e6_runtime_contract_v1"] = self._e6(d)
        d["adt_backfill"] = self._adt(d)
        d["errors"] = self.errors
        d["valid"] = not self.errors
        return d

    def _validate(self, d, counted, check_idx, seen):
        if "start" not in seen: self.err("missing section: [probe-v2/start]")
        if not self.has_end: self.err("truncated: no [probe-v2/end] line")
        if check_idx is None:
            self.err("truncated/missing: no [probe-v2/check] line; line count and FNV unverifiable")
        else:
            c = d["check"]; c["computed_lines_before"] = len(counted)
            c["computed_fnv1a32"] = fnv1a32(counted)
            if c["lines_before"] != len(counted):
                self.err(f"check: lines_before={c['lines_before']} != counted {len(counted)} content lines")
            if c["fnv1a32"] != c["computed_fnv1a32"]:
                self.err(f"check: fnv1a32=0x{c['fnv1a32']:x} != computed 0x{c['computed_fnv1a32']:x} "
                         "(transcription error or altered line)")
            if self.has_end and check_idx != len(self.section) - 1:
                self.err("check line is not immediately before [probe-v2/end]")
        if d["mode"] == "uefi":
            for key, label in [("firmware", "firmware_rev"), ("mp", "MP/MpServices"),
                               ("gop", "GOP"), ("table", "TABLE FDT/ACPI2"),
                               ("blockio", "BLOCKIO"), ("map_start", "[map/start]"),
                               ("map_end", "[map/end]")]:
                if key not in seen: self.err(f"missing section: {label}")
            if not d["fdt_summaries"]: self.err("missing section: FDT summary/absent")
            if d.get("probe_version") in ("2.1","2.2") and "image" not in seen:
                self.err("missing section: IMAGE (v2.1)")
            if not d["cpu"].get("mrs_skipped"):
                for r in ("CurrentEL", "MPIDR_EL1", "MIDR_EL1", "CNTFRQ_EL0", "CNTVCT"):
                    if r not in d["cpu"]:
                        tried = r if r != "CNTVCT" else "CNTVCT_EL0"
                        hint = " (try line present: read may have trapped/hung)" if tried in d["cpu"].get("mrs_try", []) else ""
                        self.err(f"missing section: CPU {r}{hint}")
            if isinstance(d["gop"], dict) and d["gop"].get("present") and "fb_base" not in d["gop"]:
                self.err("missing section: GOP fb_base/fb_bytes line")
            if isinstance(d["tables"], dict) and d["fdt_summaries"]:
                absent = d["fdt_summaries"][0].get("present") is False
                if (d["tables"]["FDT"] == "absent") != absent:
                    self.err(f"TABLE FDT {d['tables']['FDT']} inconsistent with FDT summary")
        elif d["mode"] == "host-test" and not d["fdt_summaries"]:
            self.err("missing section: FDT summary (host test)")
        b = d["blockio"]
        if isinstance(b, dict) and b["status"] == 0:
            idx = [h["index"] for h in b["handles"]]
            if idx != list(range(b["count"])):
                self.err(f"BlockIO: count={b['count']} but handle indices {idx}")
            for h in b["handles"]:
                if h.get("no_media"): continue
                if "id" not in h or "block" not in h:
                    self.err(f"BlockIO handle {h['index']}: incomplete (id/geometry line missing)"); continue
                want = (h["last"] + 1) * h["block"] if h["present"] else 0
                if h["bytes"] != want:
                    self.err(f"BlockIO handle {h['index']}: bytes={h['bytes']} != (last+1)*block={want}")
        mm = d["memory_map"]
        if isinstance(mm, dict) and "entries" in mm:
            es = mm["entries_list"]; conv = [e["pages"] for e in es if e["type"] == 7]
            if mm["entries"] != len(es):
                self.err(f"memory map: entries={mm['entries']} != {len(es)} M lines")
            if mm.get("desc_sz") and mm["bytes"] // mm["desc_sz"] != mm["entries"]:
                self.err(f"memory map: bytes/desc_sz={mm['bytes']//mm['desc_sz']} != entries={mm['entries']}")
            if mm["conventional_pages"] != sum(conv):
                self.err(f"memory map: conventional_pages={mm['conventional_pages']} != sum(type7)={sum(conv)}")
            if mm["largest_conventional_pages"] != (max(conv) if conv else 0):
                self.err(f"memory map: largest_conventional_pages={mm['largest_conventional_pages']} != recomputed {max(conv) if conv else 0}")

        # --- IMAGE containment (F batch 2026-12-11, merged into unified B;
        # rule unchanged from f-probe-parser-v21-image-xcheck.py) ---
        # IMAGE cross-check: [base, base+size) must be CONTAINED in one memory-map
        # entry of the stated code_type. Containment, NOT equality: real firmware
        # may merge adjacent same-type allocations, so the QEMU sole-entry equality
        # must not be extrapolated. Residual gaps, explicit: (a) code_type itself
        # has no redundant source -- forging base+code_type together into another
        # entry still passes; (b) firmware_rev likewise has NO redundant source in
        # the log and is NOT cross-checkable here (FNV = transcription check, not
        # authentication); (c) untested on real firmware: if a real loader splits
        # code/data so ImageSize exceeds the code_type entry, this would false-
        # reject -- merged here per 2026-12-11 cont-batch task as an offline
        # parser only; a real-log refusal on this check must be adjudicated,
        # not read as proof the log is forged. IMAGE absent / pre-v2.1 logs
        # (no IMAGE line) are unaffected.
        img = d["image"]
        if isinstance(img, dict) and "base" in img:
            lo, hi = img["base"], img["base"] + img["size"]
            es = mm["entries_list"] if isinstance(mm, dict) else []
            if img["size"] <= 0:
                self.err(f"IMAGE: size={img['size']} not positive")
            elif not es:
                self.err("IMAGE present but no memory-map entries; containment unverifiable")
            elif not any(e["type"] == img["code_type"] and e["start"] <= lo
                         and hi <= e["start"] + e["pages"] * 4096 for e in es):
                self.err(f"IMAGE [0x{lo:x},0x{hi:x}) not contained in any "
                         f"code_type={img['code_type']} memory-map entry")

        # ---- Tier-A UFSGEO gates (G) ----
        pos = getattr(self, "_ug_pos", {})
        if d["mode"] == "uefi" and d.get("probe_version") == "2.2":
            for key in ("ug_start", "ug_end"):
                if key not in pos: self.err(f"missing section: UFSGEO {key[3:]} (v2.2)")
        if "ufsgeo" in seen and d.get("probe_version") != "2.2":
            self.err("UFSGEO lines under a pre-v2.2 banner")
        if "ug_start" in pos:
            if "blockio" in pos and pos["ug_start"][0] < pos["blockio"][0]:
                self.err("UFSGEO start before BLOCKIO header")
            if "map_start" in pos and pos.get("ug_end", [0])[0] > pos["map_start"][0]:
                self.err("UFSGEO end after [map/start]")
            b = d["blockio"]
            if isinstance(b, dict) and b["status"] == 0:
                r = validate_ufs_geometry(counted)
                d["ufs_geometry"] = r
                for e in r["errors"]: self.err(f"ufsgeo: {e}")
            else:
                d["ufs_geometry"] = {"valid": False, "provider_ready": False,
                    "missing": ["BLOCKIO status!=0 or absent; geometry not validated"]}

    # ---- evidence feed: values or explicit "missing", never guesses ----
    def _evidence(self, d):
        fdt = d["fdt_summaries"][0] if d["fdt_summaries"] else {}
        regs = fdt.get("memory_regs") or MISSING
        gop, cpu = d["gop"], d["cpu"]
        f8 = {r: cpu.get(r, MISSING) for r in ("CurrentEL", "MPIDR_EL1", "MIDR_EL1", "CNTFRQ_EL0")}
        return {
          "F1_memory_reg": regs,  # probe caps at 8 regs/node, no ddr attrs
          "F1_note": "probe v2: at most 8 mem-reg lines per memory node, no ddr attributes; partial F1" if regs != MISSING else "no FDT memory reg in this run",
          "F2_reserved_memory": fdt.get("reserved_nodes") if "ext" in fdt else MISSING,
          "F2_memreserve": fdt.get("memreserve", []) if "ext" in fdt else MISSING,
          "F2_note": "v2.1 full /reserved-memory walk; dynamic pools without reg carry size/alignment/alloc only, allocated address not in FDT" if "ext" in fdt else "probe v2 does not walk /reserved-memory",
          "F3_overlay_splash_rdump": ([x for x in fdt.get("reserved_nodes", []) if any(s in (x["name"] + x.get("label", "")) for s in ("splash", "rdump", "ramoops"))] or "absent-in-fdt") if "ext" in fdt else MISSING,
          "F4_chosen_initrd": fdt.get("initrd", "absent-in-fdt") if "ext" in fdt else MISSING,
          "F4_bootargs_len_only": fdt.get("chosen_bootargs_len", MISSING),
          "F5_fdt_base": fdt.get("base", MISSING), "F5_fdt_totalsize": fdt.get("total", MISSING),
          "F5_entry_x0": MISSING,
          "F5_note": "v2.1 base = UEFI config-table FDT pointer; it is NOT the ABL-to-kernel entry x0",
          "F6_abl_load_range": MISSING,
          "F7_gop": gop if isinstance(gop, dict) and gop.get("present") else MISSING,
          "F8_mrs": f8,
          "F9_collection_environment": self.meta.get("collection_environment") or MISSING,
          "F9_image_sha256": self.meta.get("image_sha256") or MISSING,
          "F9_time": self.meta.get("time") or MISSING,
          "E1_dram_abl_map": "partial: F1 regs only" if regs != MISSING else MISSING,
          "E2_dynamic_pools": ({"requested": [x for x in fdt.get("reserved_nodes", []) if not x["reg"]],
                                "allocated_addresses": MISSING} if "ext" in fdt else MISSING), "E3_x0_payload_fb": "partial: GOP fb only" if isinstance(gop, dict) and gop.get("present") else MISSING,
          "E4_reuse_protection": MISSING,
          "E5_secondary_cores": "side evidence only: FDT cpu_nodes/MpServices count, entry not proven",
          "E6_disjointness": "offline, needs E1-E5", "E7_link_map": "offline, after evidence package",
          "blockio_geometry": d["blockio"],
          "ufs_geometry": d["ufs_geometry"],
          "ufs_geometry_note": "Tier-A firmware geometry only; provider_ready always false, main LUN never auto-picked, native descriptors/max-transfer/model/GPT/SMMU stay missing",
          "memory_map_note": "GetMemoryMap of the running firmware; under a self-built FD it is its own static table (self-proof loop), not E1/E2",
        }

    def _e6(self, d):
        ev, gop = d["evidence"], d["gop"]
        fb = [gop["fb_base"], gop["fb_bytes"]] if isinstance(gop, dict) and gop.get("fb_bytes") else MISSING
        return {"source": self.meta.get("collection_environment") or MISSING,
                "dram": [[r["base"], r["size"]] for r in ev["F1_memory_reg"]] if ev["F1_memory_reg"] != MISSING else MISSING,
                "reserved": ([[r["base"], r["size"]] for x in ev["F2_reserved_memory"] for r in x["reg"]]
                             if isinstance(ev["F2_reserved_memory"], list) else MISSING),
                "payload": MISSING, "framebuffer": fb,
                "fd": MISSING, "proposed": MISSING, "conventional_rows": MISSING,
                "_note": "field names = e6_check.py --runtime contract v1; 'missing' fields must be supplied from runtime FDT/ABL evidence and reviewers before e6_check can pass (it FAILs on missing by design)"}

    def _adt(self, d):
        fdt = d["fdt_summaries"][0] if d["fdt_summaries"] else {}
        walk = fdt.get("walk", {})
        return {"CurrentEL": d["cpu"].get("CurrentEL", MISSING),
                "MPIDR_EL1_boot_cpu": d["cpu"].get("MPIDR_EL1", MISSING),
                "MIDR_EL1": d["cpu"].get("MIDR_EL1", MISSING),
                "CNTFRQ_EL0": d["cpu"].get("CNTFRQ_EL0", MISSING),
                "cpu_nodes_fdt": walk.get("cpu_nodes", MISSING),
                "cpu_enable_method_count": walk.get("cpu_enable_method", MISSING),
                "psci_method": fdt.get("psci_method", MISSING),
                "mp_services": d["mp_services"],
                "memory_regs": fdt.get("memory_regs") or MISSING,
                "gop": d["gop"],
                "chip_id": MISSING, "unique_chip_id": MISSING,
                "owned_memory_size": MISSING,
                "_note": "chip_id needs value+adjudicator+written basis+scope (ADT acceptance v1); probe output supplies none of these and per-CPU MPIDR list is not collected (boot CPU only)"}

def summary(d):
    L = [f"probe v2 parse: mode={d['mode']} valid={d['valid']} "
         f"section_lines={d['section_lines']} page_lines={d['page_lines']} outside={d['lines_outside_section']}"]
    c = d["check"]
    if isinstance(c, dict):
        L.append(f"check: lines_before={c['lines_before']} computed={c['computed_lines_before']} "
                 f"fnv1a32=0x{c['fnv1a32']:x} computed=0x{c['computed_fnv1a32']:x}")
    cpu = d["cpu"]
    if "CurrentEL" in cpu:
        L.append(f"CPU: EL={cpu['EL']} MPIDR_EL1=0x{cpu.get('MPIDR_EL1',0):x} MIDR_EL1=0x{cpu.get('MIDR_EL1',0):x} "
                 f"CNTFRQ_EL0={cpu.get('CNTFRQ_EL0')} CNTVCT delta_100ms={cpu.get('CNTVCT',{}).get('delta_100ms')}")
    L.append(f"MP: {d['mp_services']}  TABLES: {d['tables']}")
    if isinstance(d["gop"], dict): L.append(f"GOP: {d['gop']}")
    for i, f in enumerate(d["fdt_summaries"]):
        L.append(f"FDT[{i}]: present={f.get('present')} total={f.get('total')} model={f.get('model')} "
                 f"mem_regs={len(f.get('memory_regs',[]))} walk={f.get('walk')} bounds={f.get('bounds')}")
    if isinstance(d["blockio"], dict):
        L.append(f"BlockIO: count={d['blockio']['count']} " +
                 ", ".join(f"#{h['index']} {h.get('bytes')}B logical={h.get('logical')}" for h in d["blockio"]["handles"]))
    if isinstance(d["memory_map"], dict):
        mm = d["memory_map"]
        L.append(f"memory_map: entries={mm.get('entries')} conventional_pages={mm.get('conventional_pages')} "
                 f"largest={mm.get('largest_conventional_pages')} unavailable={mm.get('unavailable', False)}")
    miss = [k for k, v in d["evidence"].items() if v == MISSING]
    L.append(f"evidence missing fields: {', '.join(miss)}")
    L += [f"ERROR: {e}" for e in d["errors"]] or ["errors: none"]
    return "\n".join(L) + "\n"

def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("log"); a.add_argument("--json"); a.add_argument("--summary")
    a.add_argument("--collection-environment", help="F9: e.g. 'QEMU AAVMF simulation' / 'stock system' / 'ABL' / 'self-built FD'")
    a.add_argument("--image-sha256"); a.add_argument("--time")
    x = a.parse_args()
    meta = {"collection_environment": x.collection_environment, "image_sha256": x.image_sha256, "time": x.time}
    d = Parser(Path(x.log).read_text(errors="replace"), meta).parse()
    d["input"] = str(x.log)
    js = json.dumps(d, indent=1, ensure_ascii=False) + "\n"
    if x.json: Path(x.json).write_text(js)
    else: sys.stdout.write(js)
    s = summary(d)
    if x.summary: Path(x.summary).write_text(s)
    sys.stderr.write(s)
    return 0 if d["valid"] else 1

if __name__ == "__main__":
    sys.exit(main())
