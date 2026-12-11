#!/usr/bin/env python3
"""Offline parsers for yudi unlock-day tiers 1C (kernel-log filtered lines)
and 2B (ABL log), per board-runtime-source-20261211 contract C8/C9.

OFFLINE ONLY. This file contains no device, network, or subprocess code:
it reads a text file that a human already captured under a separate,
written approval, and emits a bounded JSON excerpt. It cannot collect
anything by itself. Real-device collection needs its own approval tier
(1C / 2B) and is NOT authorized by this code existing.

Fail-stop rules implemented here:
  - F9 environment self-description (source/version/time) is mandatory;
    without it the batch is refused (contract C1).
  - Input larger than the cap, or a base+size that overflows 64 bits,
    is a hard failure / flagged item, never silently wrapped.
  - Missing items stay missing (explicit nulls / counts); nothing is
    inferred from other platforms, and CMA pool<->node pairing is only
    reported when the filtered stream strictly interleaves, and even
    then it is labelled order-inferred, not proven.
  - 2B: any line that looks like it carries a unique identifier or a
    kernel command line is dropped whole (counted, never excerpted).
"""
import argparse
import hashlib
import json
import re
import sys

CAPS = {"1c": 8 * 1024 * 1024, "2b": 16 * 1024 * 1024}
MAX_LINE = 4096
MAX_EXCERPT_LINES = 2000
U64 = 1 << 64

# ---- 1C patterns (generic Linux formats; yudi wording unverified) ----
RE_CMA_POOL = re.compile(
    r"Reserved memory: created CMA memory pool at (?:0x)?([0-9a-fA-F]+),"
    r" size (\d+) (B|KiB|MiB|GiB)")
RE_CMA_RESERVED = re.compile(r"\bcma: Reserved (\d+) (B|KiB|MiB|GiB) at (?:0x)?([0-9a-fA-F]+)")
RE_NODE = re.compile(
    r"OF: reserved mem: initialized node ([A-Za-z0-9_\-.@]+(?:,[A-Za-z0-9_\-.@]+)?)"
    r"(?:, compatible id ([A-Za-z0-9,_\-]+))?")
RE_OF_RANGE = re.compile(
    r"OF: reserved mem: (?:0x)?([0-9a-fA-F]+)\.\.(?:0x)?([0-9a-fA-F]+)"
    r" \((\d+) (B|KiB|MiB|GiB)\)")
RE_ZONE = re.compile(r"^\s*.*?\b(DMA32|DMA|Normal|Movable)\s+\[mem (?:0x)?([0-9a-fA-F]+)-(?:0x)?([0-9a-fA-F]+)\]")
RE_MEMORY = re.compile(r"\bMemory: (\d+)K/(\d+)K available")
RE_MACHINE = re.compile(r"Machine model: (.+?)\s*$")
UNITS = {"B": 1, "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3}

# ---- 2B patterns (ABL wording on yudi is UNVERIFIED; precedents only) ----
RE_RAM_ENTRY = re.compile(
    r"RAM Entry (\d+)\D{0,20}?Base[:= ]+(?:0x)?([0-9a-fA-F]+)"
    r"\D{0,20}?(?:Size|Length)[:= ]+(?:0x)?([0-9a-fA-F]+)", re.I)
RE_ADD_BASE = re.compile(
    r"Add Base[:= ]+(?:0x)?([0-9a-fA-F]+)\D{0,30}?"
    r"(?:Available Length|Length|Size)[:= ]+(?:0x)?([0-9a-fA-F]+)", re.I)
RE_MEM_BASE = re.compile(r"Memory Base(?: Address)?[:= ]+(?:0x)?([0-9a-fA-F]+)", re.I)
KEYWORDS = re.compile(
    r"\b(RAM|Memory|DTB|DeviceTree|Overlay|EBS|ExitBootServices|"
    r"kernel|ramdisk|initrd|load(?:ed|ing)?|protect\w*|TZ|hypervisor|"
    r"reserved|fixup)\b", re.I)
# Whole-line drop: identifiers / command line never enter the excerpt.
SENSITIVE = re.compile(
    r"serial|imei|meid|\bmac\b|cmdline|command line|androidboot\.|"
    r"\buuid\b|\buid\b|certificate|private|password|token|"
    r"bootargs|cpuid|chip.?id|ecid", re.I)


def load(path, tier):
    with open(path, "rb") as fh:
        raw = fh.read(CAPS[tier] + 1)
    if len(raw) > CAPS[tier]:
        raise SystemExit(f"FAIL_STOP input exceeds {CAPS[tier]} B cap for tier {tier}")
    text = raw.decode("utf-8", "replace")
    lines, oversize = [], 0
    for ln in text.splitlines():
        if len(ln) > MAX_LINE:
            oversize += 1
            continue  # skipped whole, counted; never truncated into evidence
        lines.append(ln)
    return raw, lines, oversize


def region(base, size, exact=True):
    r = {"base": base, "size_reported": size, "size_exact": exact,
         "end_exclusive": None, "flags": []}
    if size == 0:
        r["flags"].append("zero_size")
    if base + size > U64:
        r["flags"].append("overflow_u64")  # end stays null, no wrap
    else:
        r["end_exclusive"] = base + size
    return r


def overlaps(regions):
    out, ok = [], [r for r in regions if r["end_exclusive"] and r["size_reported"]]
    for i in range(len(ok)):
        for j in range(i + 1, len(ok)):
            a, b = ok[i], ok[j]
            if a["base"] < b["end_exclusive"] and b["base"] < a["end_exclusive"]:
                out.append([a["base"], b["base"]])
    return out


def parse_1c(lines, fdt_sizes=None):
    pools, nodes, ranges, zones, events = [], [], [], [], []
    machine = memory = None
    cma_reserved = []
    for ln in lines:
        if m := RE_CMA_POOL.search(ln):
            # Generic kernel prints size >> 20 for MiB: reported size is a
            # floor, not exact bytes. Exact size must come from 1B FDT.
            size = int(m.group(2)) * UNITS[m.group(3)]
            pools.append(region(int(m.group(1), 16), size, exact=(m.group(3) == "B")))
            events.append(("pool", len(pools)-1))
        elif m := RE_NODE.search(ln):
            nodes.append({"name": m.group(1), "compatible": m.group(2)})
            events.append(("node", len(nodes)-1))
        elif m := RE_OF_RANGE.search(ln):
            lo, hi = int(m.group(1), 16), int(m.group(2), 16)
            r = region(lo, hi - lo + 1 if hi >= lo else 0)
            if hi < lo:
                r["flags"].append("inverted_range")
            ranges.append(r)
        elif m := RE_CMA_RESERVED.search(ln):
            cma_reserved.append(region(int(m.group(3), 16),
                                       int(m.group(1)) * UNITS[m.group(2)],
                                       exact=(m.group(2) == "B")))
        if m := RE_ZONE.search(ln):
            lo, hi = int(m.group(2), 16), int(m.group(3), 16)
            z = region(lo, hi - lo + 1 if hi >= lo else 0)
            z["zone"] = m.group(1)
            if hi < lo:
                z["flags"].append("inverted_range")
            zones.append(z)
        if m := RE_MEMORY.search(ln):
            memory = {"available_kib": int(m.group(1)), "total_kib": int(m.group(2))}
        if m := RE_MACHINE.search(ln):
            machine = m.group(1)
    # Pairing: generic kernel prints "created CMA pool" inside a node's
    # init, before that node's "initialized node" line; other (non-CMA)
    # nodes also print initialized lines, so strict alternation would be
    # wrong. A pool pairs only with the node event immediately after it.
    # Filtered capture may have dropped lines, so this stays
    # order-inferred, never proven; unpaired pools stay unpaired.
    pairing, unpaired = [], 0
    for i, (kind, idx) in enumerate(events):
        if kind != "pool":
            continue
        if i + 1 < len(events) and events[i + 1][0] == "node":
            n, p = nodes[events[i + 1][1]], pools[idx]
            pairing.append({"node": n["name"], "base": p["base"],
                            "size_reported": p["size_reported"]})
        else:
            unpaired += 1
    pairing_status = ("order_inferred_not_proven" if pairing
                      else "not_paired")
    out = {
        "tier": "1C", "machine_model": machine,
        # Machine model present => capture still contains early boot.
        # Absent => buffer may have rolled past boot; items may be missing.
        "boot_segment_present": machine is not None,
        "memory": memory, "zones": zones, "cma_pools": pools,
        "cma_reserved_lines": cma_reserved, "initialized_nodes": nodes,
        "of_reserved_ranges": ranges,
        "pool_count": len(pools), "node_count": len(nodes),
        "pairing_status": pairing_status, "pairing": pairing or None,
        "unpaired_pools": unpaired,
        "pool_overlaps_reported": overlaps(pools),
        "semantics": "Linux CMA allocation choices for that Android boot; "
                     "whether they are FD forbidden zones is a review "
                     "decision (runtime-source report conclusion 2), "
                     "not decided here",
    }
    if fdt_sizes is not None and pairing:
        # Cross-check reported (floored) size against exact 1B FDT size.
        checks = []
        for p in pairing:
            exact = fdt_sizes.get(p["node"])
            checks.append({"node": p["node"], "fdt_size": exact,
                           "consistent": None if exact is None else
                           p["size_reported"] <= exact <
                           p["size_reported"] + 1024**2})
        out["fdt_size_crosscheck"] = checks
    return out


def parse_2b(lines):
    entries, adds, bases, excerpt = [], [], [], []
    dropped = 0
    for ln in lines:
        ln = re.sub(r"^\(bootloader\)\s*", "", ln).rstrip()
        if not ln:
            continue
        if SENSITIVE.search(ln):
            dropped += 1
            continue
        if m := RE_RAM_ENTRY.search(ln):
            r = region(int(m.group(2), 16), int(m.group(3), 16))
            r["index"] = int(m.group(1))
            entries.append(r)
        elif m := RE_ADD_BASE.search(ln):
            adds.append(region(int(m.group(1), 16), int(m.group(2), 16)))
        if m := RE_MEM_BASE.search(ln):
            bases.append(int(m.group(1), 16))
        if KEYWORDS.search(ln) and len(excerpt) < MAX_EXCERPT_LINES:
            excerpt.append(ln)
    return {
        "tier": "2B", "ram_entries": entries, "add_base_regions": adds,
        "memory_base_values": bases, "keyword_excerpt": excerpt,
        "excerpt_truncated": len(excerpt) >= MAX_EXCERPT_LINES,
        "sensitive_lines_dropped": dropped,
        "supplies_e1": bool(entries or adds),
        "note": "no RAM lines is a valid negative result ('log does not "
                "supply E1'); available segments are not the full DRAM "
                "map and must be reconciled with 1B F1. Android-boot "
                "load addresses are ABL-behaviour evidence only, not E3 "
                "for a later FD boot",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tier", choices=["1c", "2b"])
    ap.add_argument("input")
    ap.add_argument("--f9-source", required=True)
    ap.add_argument("--f9-version", required=True)
    ap.add_argument("--f9-time", required=True)
    ap.add_argument("--fdt-sizes", help="optional JSON {node: exact_size} from 1B")
    a = ap.parse_args(argv)
    raw, lines, oversize = load(a.input, a.tier)
    fdt = None
    if a.fdt_sizes:
        with open(a.fdt_sizes) as fh:
            fdt = json.load(fh)
    result = parse_1c(lines, fdt) if a.tier == "1c" else parse_2b(lines)
    result["f9"] = {"source": a.f9_source, "version": a.f9_version, "time": a.f9_time}
    result["input"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                       "lines": len(lines), "oversize_lines_skipped": oversize}
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
