#!/usr/bin/env python3
"""E batch DRAFT parser, UNAPPROVED GOPX schema (2026-12-11): isolated copy of
probe_parser_v21.py ad258302...; in-use v2.1 parser untouched. Adds only the
v2.2-gopx-draft lines (schema yudi-probe-v2-parsed/2-draft), replays
DarwinBoot route selection + BootVideo geometry as a labelled DERIVED gate,
and keeps faithful-but-bad firmware values valid=true with anomalies listed
(valid never means bootable). v2/v2.1 logs parse as before; GOPX lines in a
non-2.2 log, or legacy GOP lines in a 2.2 log, are errors.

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
 "gopx_handles": re.compile(r"^GOPX handles status=0x([0-9a-f]+) count=(\d+) protocol_ok=(\d+) protocol_fail=(\d+) console_handle_idx=(-?\d+)$"),
 "gopx_console": re.compile(r"^GOPX console status=0x([0-9a-f]+) handle=(present|null) gop=(present|present-on-error|null) mode=(present|null|na) info=(present|null|na) instance_idx=(-?\d+) instance_matches=(\d+)$"),
 "gopx_locate": re.compile(r"^GOPX locate status=0x([0-9a-f]+) gop=(present|present-on-error|null) mode=(present|null|na) info=(present|null|na) instance_idx=(-?\d+) instance_matches=(\d+)$"),
 "gopx_identity": re.compile(r"^GOPX identity same_instance=(yes|no|unknown)$"),
 "gopx_mode":  re.compile(r"^GOPX (console|locate) mode mode=(\d+) max_mode=(\d+) sizeofinfo=(\d+) fb_base=0x([0-9a-f]+) fb_bytes=(\d+)$"),
 "gopx_info":  re.compile(r"^GOPX (console|locate) info version=(\d+) (\d+)x(\d+) stride_px=(\d+) format=(\d+) masks=0x([0-9a-f]+),0x([0-9a-f]+),0x([0-9a-f]+),0x([0-9a-f]+)$"),
 "gopx_withheld": re.compile(r"^GOPX (console|locate) info withheld sizeofinfo<36$"),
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
 "map_start":  re.compile(r"^\[map/start\] status=0x([0-9a-f]+) bytes=(\d+) desc_sz=(\d+) desc_ver=(\d+)$"),
 "map_m":      re.compile(r"^M type=(\d+) start=0x([0-9a-f]+) pages=(\d+) attr=0x([0-9a-f]+)$"),
 "map_end":    re.compile(r"^\[map/end\] entries=(\d+) conventional_pages=(\d+) largest_conventional_pages=(\d+)$"),
 "map_unavail": re.compile(r"^\[map/end\] unavailable$"),
 "host_no_dtb": re.compile(r"^host: cannot open dtb$"),
 "check":      re.compile(r"^\[probe-v2/check\] lines_before=(\d+) fnv1a32=0x([0-9a-f]+)$"),
 "end":        re.compile(r"^\[probe-v2/end\]$"),
}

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
             "gop": MISSING, "gopx": MISSING, "tables": MISSING, "fdt_summaries": [],
             "blockio": MISSING, "memory_map": MISSING, "check": MISSING, "image": MISSING}
        seen = set(); fdt = None; blocks = {}; map_entries = []
        page_lines = 0; check_idx = None; counted = []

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
                d["probe_version"] = "2.2-gopx-draft" if "v2.2-gopx" in g[0] else "2.1" if "v2.1" in g[0] else "2"
                if d["probe_version"] == "2.2-gopx-draft": d["schema"] = "yudi-probe-v2-parsed/2-draft"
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
            elif k.startswith("gopx_"):
                if not isinstance(d["gopx"], dict): d["gopx"] = {}
                x = d["gopx"]
                if k == "gopx_handles":
                    once(k, ln); x["handles"] = {"status": hx(g[0]), "count": int(g[1]),
                        "protocol_ok": int(g[2]), "protocol_fail": int(g[3]), "console_handle_idx": int(g[4])}
                elif k in ("gopx_console", "gopx_locate"):
                    once(k, ln); r = k[5:]
                    v = {"status": hx(g[0])}; n = 1
                    if r == "console": v["handle"] = g[1]; n = 2
                    v.update(gop=g[n], mode_state=g[n+1], info_state=g[n+2],
                             instance_idx=int(g[n+3]), instance_matches=int(g[n+4]))
                    x[r] = v
                elif k == "gopx_identity":
                    once(k, ln); x["same_instance"] = g[0]
                else:
                    r = g[0]; once(f"{k}_{r}", ln); x.setdefault(r, {})
                    if k == "gopx_mode":
                        x[r]["mode"] = {"mode": int(g[1]), "max_mode": int(g[2]), "size_of_info": int(g[3]),
                                        "fb_base": hx(g[4]), "fb_bytes": int(g[5])}
                    elif k == "gopx_info":
                        x[r]["info"] = {"version": int(g[1]), "width": int(g[2]), "height": int(g[3]),
                            "stride_px": int(g[4]), "format": int(g[5]),
                            "masks_rgb_reserved": [hx(v) for v in g[6:10]]}
                    else:
                        x[r]["info_withheld"] = "sizeofinfo<36"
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
                once(k, ln); d["blockio"] = {"status": hx(g[0]), "count": int(g[1]),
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
            elif k == "map_start":
                once(k, ln); d["memory_map"] = {"status": hx(g[0]), "bytes": int(g[1]),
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
        self._validate_gopx(d, seen)
        if d["mode"] == "uefi":
            for key, label in [("firmware", "firmware_rev"), ("mp", "MP/MpServices"),
                               ("gop", "GOP"), ("table", "TABLE FDT/ACPI2"),
                               ("blockio", "BLOCKIO"), ("map_start", "[map/start]"),
                               ("map_end", "[map/end]")]:
                if key == "gop" and d.get("probe_version") == "2.2-gopx-draft": continue
                if key not in seen: self.err(f"missing section: {label}")
            if not d["fdt_summaries"]: self.err("missing section: FDT summary/absent")
            if d.get("probe_version") in ("2.1", "2.2-gopx-draft") and "image" not in seen:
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

    def _validate_gopx(self, d, seen):
        """Structural errors only; bad-but-faithful firmware values become
        anomalies + a derived consumer gate, never a parse error."""
        v22 = d.get("probe_version") == "2.2-gopx-draft"
        gx = [k for k in seen if k.startswith("gopx_")]
        if not v22:
            if gx: self.err(f"GOPX lines in non-2.2 log: {sorted(gx)}")
            return
        if "gop" in seen or "gop_fb" in seen: self.err("legacy GOP lines in 2.2-gopx log")
        x = d["gopx"] if isinstance(d["gopx"], dict) else {}
        for k in ("gopx_handles", "gopx_console", "gopx_locate", "gopx_identity"):
            if k not in seen: self.err(f"missing section: {k}")
        if not all(k in x for k in ("handles", "console", "locate", "same_instance")): return
        n0, h, U32, U64 = len(self.errors), x["handles"], 1 << 32, 1 << 64
        def rng(name, v, lim):
            if not 0 <= v < lim: self.err(f"GOPX {name}={v} out of range")
        rng("handles.status", h["status"], U64)
        for k in ("count", "protocol_ok", "protocol_fail"): rng(k, h[k], U64)
        if h["status"] and (h["count"] or h["protocol_ok"] or h["protocol_fail"] or h["console_handle_idx"] != -1):
            self.err("GOPX handles failed but count/ok/fail/idx not zeroed")
        if not h["status"] and h["protocol_ok"] + h["protocol_fail"] != h["count"]:
            self.err("GOPX protocol_ok+protocol_fail != count")
        if not -1 <= h["console_handle_idx"] < max(h["count"], 1) or (not h["count"] and h["console_handle_idx"] != -1):
            self.err("GOPX console_handle_idx out of bounds")
        x["anomalies"] = []
        for r in ("console", "locate"):
            v = x[r]; rng(f"{r}.status", v["status"], U64)
            trusted = v["status"] == 0 and v["gop"] == "present"
            if v["status"] == 0 and v["gop"] == "present-on-error": self.err(f"GOPX {r} present-on-error with status 0")
            if v["status"] and v["gop"] == "present": self.err(f"GOPX {r} gop=present with non-zero status")
            if not trusted and (v["mode_state"] != "na" or v["info_state"] != "na"): self.err(f"GOPX {r} mode/info not na when untrusted")
            if trusted and v["mode_state"] == "null" and v["info_state"] != "na": self.err(f"GOPX {r} info not na when mode null")
            if (v["instance_idx"] == -1) != (v["instance_matches"] == 0): self.err(f"GOPX {r} idx/matches inconsistent")
            if not -1 <= v["instance_idx"] < max(h["count"], 1) or v["instance_matches"] > h["count"]:
                self.err(f"GOPX {r} instance idx/matches out of bounds")
            if not trusted and v["instance_matches"]: self.err(f"GOPX {r} instance matched when untrusted")
            want_mode = trusted and v["mode_state"] == "present"
            if ("mode" in v) != want_mode: self.err(f"GOPX {r} mode line presence != state")
            if not want_mode or "mode" not in v:
                if not want_mode and ("info" in v or "info_withheld" in v): self.err(f"GOPX {r} info line without mode")
                continue
            m = v["mode"]
            for k in ("mode", "max_mode"): rng(f"{r}.{k}", m[k], U32)
            for k in ("size_of_info", "fb_base", "fb_bytes"): rng(f"{r}.{k}", m[k], U64)
            if m["max_mode"] == 0 or m["mode"] >= m["max_mode"]:
                x["anomalies"].append(f"{r}: mode={m['mode']} not in 0..max_mode-1 (max_mode={m['max_mode']} is a count)")
            if m["size_of_info"] < 36: x["anomalies"].append(f"{r}: sizeofinfo={m['size_of_info']}<36")
            want_info = v["info_state"] == "present" and m["size_of_info"] >= 36
            want_wh = v["info_state"] == "present" and m["size_of_info"] < 36
            if ("info" in v) != want_info or ("info_withheld" in v) != want_wh:
                self.err(f"GOPX {r} info/withheld line != info_state+sizeofinfo")
            if want_info and "info" in v:
                i = v["info"]
                for k in ("version", "width", "height", "stride_px", "format"): rng(f"{r}.{k}", i[k], U32)
                for j, mv in enumerate(i["masks_rgb_reserved"]): rng(f"{r}.mask{j}", mv, U32)
                if i["version"]: x["anomalies"].append(f"{r}: info version={i['version']} (spec 0, no consumer)")
                if i["format"] >= 4: x["anomalies"].append(f"{r}: format={i['format']} illegal enum")
        c, l = x["console"], x["locate"]
        both = all(v["status"] == 0 and v["gop"] == "present" for v in (c, l))
        if (x["same_instance"] != "unknown") != both: self.err("GOPX same_instance != both-routes-trusted")
        if x["same_instance"] == "yes":
            if (c["instance_idx"], c["instance_matches"]) != (l["instance_idx"], l["instance_matches"]):
                self.err("GOPX same instance but idx/matches differ")
            if any(c.get(k) != l.get(k) for k in ("mode_state", "info_state", "mode", "info", "info_withheld")):
                self.err("GOPX same instance but route fields differ")
        if x["same_instance"] == "no" and c["instance_idx"] >= 0 and c["instance_idx"] == l["instance_idx"]:
            self.err("GOPX different instances share first handle idx")
        if len(self.errors) != n0: return
        # Derived replay of DarwinBoot.c ReadBootVideo + BootVideo.h. EFI_ERROR
        # is the top bit; a non-zero non-error status would proceed in
        # DarwinBoot but the probe withheld the pointer, hence UNKNOWN.
        err = lambda s: s >= 1 << 63
        sel, gate = None, None
        if not err(c["status"]):
            sel = "console"; gate = "UNKNOWN-NONZERO-NONERROR" if c["status"] else None
        elif l["status"] == (1 << 63) | 14:  # EFI_NOT_FOUND
            gate = "NO-GOP-VIDEO-ZERO"
        elif err(l["status"]): gate = "FAIL-STATUS"
        else:
            sel = "locate"; gate = "UNKNOWN-NONZERO-NONERROR" if l["status"] else None
        v = x[sel] if sel else {}
        if sel and gate is None:
            if v["gop"] != "present": gate = "FAIL-GOP-NULL-DEREF-RISK"  # BootVideo.h derefs Gop unchecked
            elif v["mode_state"] != "present" or v["info_state"] != "present" or v["mode"]["size_of_info"] < 36:
                gate = "COMPROMISED-DATA"
            elif v["info"]["format"] != 1: gate = "UNSUPPORTED-FORMAT"
            else:
                i, m = v["info"], v["mode"]; row = i["stride_px"] * 4
                gate = ("FIELDS-OK" if i["width"] and i["height"] and i["stride_px"] >= i["width"]
                        and i["height"] <= (U64 - 1) // row and m["fb_base"] and not m["fb_base"] & 3
                        and m["fb_bytes"] >= row * i["height"] and m["fb_base"] <= U64 - 1 - m["fb_bytes"]
                        else "COMPROMISED-DATA")
        i = v.get("info", {})
        x["darwinboot_derived"] = {"selected_route": sel or "none", "bootvideo": gate,
            "d1_geometry": ("OK" if i.get("width", 0) <= 16384 and i.get("height", 0) <= 16384
                            else "STOP-too-large") if gate == "FIELDS-OK" else "STOP",
            "_note": "derived from probe lines only; not hardware/boot evidence, FB write, backlight, ExitBootServices persistence and /arm-io still unproven"}
        if gate == "NO-GOP-VIDEO-ZERO":
            d["gop"] = {"present": False, "reason": "EFI_NOT_FOUND after console error"}
        elif sel and "info" in v:  # compat view = SELECTED route, never blind locate
            d["gop"] = {"present": True, "selected_route": sel, **{k: i[k] for k in ("width", "height", "stride_px", "format")},
                        "blt_only": i["format"] == 3, "fb_base": v["mode"]["fb_base"], "fb_bytes": v["mode"]["fb_bytes"],
                        "size_of_info": v["mode"]["size_of_info"]}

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
          "memory_map_note": "GetMemoryMap of the running firmware; under a self-built FD it is its own static table (self-proof loop), not E1/E2",
        }

    def _e6(self, d):
        ev, gop = d["evidence"], d["gop"]
        gx = d.get("gopx"); gate_ok = not isinstance(gx, dict) or gx.get("darwinboot_derived", {}).get("bootvideo") == "FIELDS-OK"
        fb = [gop["fb_base"], gop["fb_bytes"]] if gate_ok and isinstance(gop, dict) and gop.get("fb_bytes") else MISSING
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
