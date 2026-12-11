"""yudi reserved-memory semantics gate -- ISOLATED DRAFT, UNAPPROVED.

Overlay only: consumes the unified probe parser's dict (fdt_summaries[0])
or a bare {"reserved_nodes": [...], "memreserve": [...]} mapping.  It does
not modify the parser, gate_mem.py, the probe, or any in-use path.

Semantics folded in (cont-20261211-1457/c-memory, pinned vendor kernel
Xiaomi_Kernel_OpenSource yudi-t-oss 202c7eaa...):
 N1 drivers/of/fdt.c __fdt_scan_reserved_mem: status=disabled nodes are
    skipped (kernel does not reserve them); nodes with neither reg nor
    size are silently ignored (not saved, no error); FDT /memreserve/
    header entries are reserved separately, before /reserved-memory.
 N2 drivers/of/of_reserved_mem.c: size-only nodes are allocated at kernel
    runtime (memblock_find_in_range); in the two files read there is no
    qcom/xiaomi hook and no DT reg write-back.  So a runtime FDT whose
    CMA pools carry size but no reg is the EXPECTED shape, not an error,
    and the allocated address is not in the FDT (kernel log only).
    Scope limit: two files read; other vendor hooks in the tree and any
    ABL DT fixup remain unverified.

Hard limits, by design:
 - "kernel does not reserve / silently ignores" never becomes "free" or
   "safe to reuse".  Disabled-with-reg ranges stay in the conservative
   forbidden list (tagged); inert and dynamic nodes stay unknown-
   occupancy with range=None.  E4 reuse protection is not decided here.
 - No address is ever guessed.  In particular the commented-out /
   mainline trust_ui_vm candidate interval (N3) is NOT in this file and
   is never added: an inert node contributes no range.  Only a reg
   actually measured in the supplied FDT can produce a range, and for
   the statically-inert names that is flagged for human review.
 - Structural malformation is the only REJECT.  Deviation from the
   static yudi profile is an anomaly for review, because ABL fixup is
   exactly what a runtime capture is meant to reveal.
"""
SCHEMA = "yudi-reserved-memory-semantics/1-draft-UNAPPROVED"
U64 = 1 << 64

# Static profile from the in-case host reference walk (54 nodes:
# 37 fixed-enabled + 1 disabled-with-reg + 14 size-only + 2 inert).  Names only, no addresses:
# the profile judges shape, never location.
PROFILE_DYNAMIC = {
    "sp_region", "linux,cma", "va_md_mem_region", "user_contig_region",
    "qseecom_region", "non_secure_display_region", "demura_heap_region",
    "qseecom_ta_region", "cnss_wlan_region", "audio_cma_region",
    "adsp_heap_region", "sdsp_region", "cdsp_eva_region", "mem_dump_region",
}
PROFILE_INERT = {"trust_ui_vm_region", "ramoops_region"}
PROFILE_DISABLED = {"mpss_region"}
KNOWN_STATUS = {None, "okay", "ok", "disabled"}


def _stem(name):
    return str(name).split("@", 1)[0]


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _range_problem(r):
    if not isinstance(r, dict) or not _is_int(r.get("base")) or not _is_int(r.get("size")):
        return "range not {base:int,size:int}"
    if r["base"] < 0 or r["size"] <= 0:
        return "negative base or non-positive size"
    if r["base"] + r["size"] > U64:
        return "u64 overflow"
    return None


def classify(d, profile=True):
    """Return the semantics verdict dict.  Never raises on shape alone."""
    fdt = d
    if isinstance(d, dict) and d.get("fdt_summaries"):
        fdt = d["fdt_summaries"][0]
    if not isinstance(fdt, dict):
        fdt = {}
    nodes = fdt.get("reserved_nodes")
    errors, anomalies, rows = [], [], []
    if not isinstance(nodes, list) or not nodes:
        errors.append("reserved_nodes absent/empty: no /reserved-memory walk to judge")
        nodes = []
    seen_idx, seen_name = set(), set()
    for n in nodes:
        if not isinstance(n, dict) or not n.get("name"):
            errors.append(f"node without name: {n!r}"); continue
        name, stem = n["name"], _stem(n["name"])
        if n.get("index") in seen_idx and n.get("index") is not None:
            errors.append(f"{name}: duplicate index {n.get('index')}")
        seen_idx.add(n.get("index"))
        if name in seen_name:
            errors.append(f"{name}: duplicate node name")
        seen_name.add(name)
        status = n.get("status")
        if status not in KNOWN_STATUS:
            errors.append(f"{name}: unknown status {status!r} (N1 covers disabled only; not assumed)")
            continue
        reg = n.get("reg") or []
        if not isinstance(reg, list):
            errors.append(f"{name}: reg not a list"); continue
        bad = [p for p in (_range_problem(r) for r in reg) if p]
        if bad:
            errors.append(f"{name}: malformed reg ({'; '.join(bad)})"); continue
        size = n.get("size")
        if size is not None and (not _is_int(size) or size <= 0):
            errors.append(f"{name}: size present but not a positive int ({size!r})"); continue
        if reg and size is not None:
            anomalies.append(f"{name}: both reg and size; kept as fixed, size ignored pending review")
        disabled = status == "disabled"
        if disabled and reg:
            cls, kernel = "DISABLED-WITH-REG", "not reserved by kernel (N1); ABL/TZ/subsystem occupancy and page protection unknown"
        elif disabled:
            cls, kernel = "DISABLED-NO-REG", "skipped by kernel (N1); allocates nothing"
        elif reg:
            cls, kernel = "FIXED-ENABLED", "reserved from reg"
        elif size is not None:
            cls, kernel = "DYNAMIC-SIZE-ONLY", "allocated at kernel runtime, no DT reg write-back in files read (N2); address not in FDT"
        else:
            cls, kernel = "INERT-NO-REG-NO-SIZE", "silently ignored by kernel (N1), even if alloc-ranges/compatible present; occupancy unknown"
        rows.append({"name": name, "stem": stem, "class": cls, "status": status,
                     "ranges": [{"base": r["base"], "size": r["size"]} for r in reg],
                     "size": size, "kernel_behaviour": kernel})
        if profile:
            if stem in PROFILE_DYNAMIC and cls != "DYNAMIC-SIZE-ONLY":
                anomalies.append(f"{name}: static CMA pool now {cls} -- pre-kernel (ABL/DT) change candidate, review; N2 says the kernel does not write reg back")
            if stem in PROFILE_INERT and cls != "INERT-NO-REG-NO-SIZE":
                anomalies.append(f"{name}: statically inert node now {cls} -- measured shape only, human review required before any table use")
            if stem in PROFILE_DISABLED and cls != "DISABLED-WITH-REG":
                anomalies.append(f"{name}: statically disabled node now {cls} -- review; not released either way")
    if profile and rows:
        stems = {r["stem"] for r in rows}
        for s in sorted((PROFILE_DYNAMIC | PROFILE_INERT | PROFILE_DISABLED) - stems):
            anomalies.append(f"{s}: in static profile but absent at runtime -- review, absence proves nothing about occupancy")
    memrsv = []
    for i, r in enumerate(fdt.get("memreserve") or []):
        p = _range_problem(r)
        if p:
            errors.append(f"memreserve[{i}]: malformed ({p})")
        else:
            memrsv.append({"base": r["base"], "size": r["size"]})
    forbidden = (
        [{"id": r["name"], "class": r["class"], **g} for r in rows
         if r["class"] in ("FIXED-ENABLED", "DISABLED-WITH-REG") for g in r["ranges"]]
        + [{"id": f"memreserve[{i}]", "class": "MEMRESERVE", **g} for i, g in enumerate(memrsv)])
    unknown = [r["name"] for r in rows if r["class"] in
               ("DYNAMIC-SIZE-ONLY", "INERT-NO-REG-NO-SIZE", "DISABLED-NO-REG")]
    counts = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    counts["MEMRESERVE"] = len(memrsv)
    return {
        "schema": SCHEMA, "approved": False, "hardware_evidence": False,
        "verdict": "REJECT-STRUCTURAL" if errors else "SEMANTICS-OK-UNPROVEN",
        "errors": errors, "anomalies": anomalies, "counts": counts,
        "nodes": rows, "memreserve": memrsv,
        "conservative_forbidden": forbidden,
        "unknown_occupancy": unknown,
        "e2_allocated_addresses": "missing" if counts.get("DYNAMIC-SIZE-ONLY") else "no dynamic pools in this FDT",
        "e4_reuse_protection": "missing (N1 narrows kernel behaviour only)",
        "no_reg_is_not_an_error_when": [
            "size-only pool (N2: runtime allocation, no reg write-back in files read)",
            "no reg and no size (N1: kernel silently ignores)",
            "disabled, with or without reg (N1: skipped)",
            "memreserve empty or present (separate header list, N1)"],
        "limits": ["ABL DT fixup unverified", "vendor hooks outside the two files read unverified",
                   "kernel-ignored != free/safe", "candidate intervals never auto-added"],
    }
