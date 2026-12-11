#!/usr/bin/env python3
# Synthetic tests for gate_mem.py. Identity cases are end-to-end: synthetic
# 8x8 GOPX lines in the in-case QEMU log shell, run through the pinned 1432E
# DRAFT parser read-only, then the overlay. Memory variants that the QEMU
# shell cannot express (FDT reserved/initrd, broken map) mutate a deepcopy
# of a real parse, keeping the parser's shapes. Nothing here is hardware
# evidence; the draft parser file is hash-checked unchanged at the end.
import copy, hashlib, importlib.util, sys
from pathlib import Path
ROOT = Path.home() / "workspace/yudi-prep"
sys.path.insert(0, str(Path(__file__).parent))
from gate_mem import evaluate
E = ROOT / "cont-20261211-1432/e-gop-probe"
spec = importlib.util.spec_from_file_location("pp", E / "probe_parser_v22_draft.py")
pp = importlib.util.module_from_spec(spec); spec.loader.exec_module(pp)
raw = (ROOT / "adt-probe-batch2-20261211/tests/qemu-serial-v21.log").read_text(errors="replace")
sec = raw[raw.index("[probe-v2/start]"):raw.index("[probe-v2/end]") + 14].splitlines()
PAGE = "-- page: press any key (auto in 10s) --"
B22 = "[probe-v2/start] yudi read-only probe v2.2-gopx-draft UNAPPROVED (offline draft)"
DEV, INV, NF = "8000000000000007", "8000000000000002", "800000000000000e"
MMIO = "4000000"          # QEMU shell type-11 descriptor 0x4000000..0x8000000

def make(lines):
    out, done = [], False
    for l in sec:
        if l.startswith("[probe-v2/start]"): out.append(B22); continue
        if l.startswith("GOP "):
            if not done: out += lines; done = True
            continue
        if l.startswith("[probe-v2/check]") or l == "[probe-v2/end]": continue
        out.append(l)
    c = [l for l in out if l != PAGE]
    out += [f"[probe-v2/check] lines_before={len(c)} fnv1a32=0x{pp.fnv1a32(c):x}",
            "[probe-v2/end]"]
    return "\n".join(out) + "\n"

def parse(lines): return pp.Parser(make(lines), {}).parse()
H = lambda s="0", n=1, ok=1, f=0, ch=0: f"GOPX handles status=0x{s} count={n} protocol_ok={ok} protocol_fail={f} console_handle_idx={ch}"
C = lambda s="0", hd="present", g="present", mo="present", i="present", idx=0, m=1: f"GOPX console status=0x{s} handle={hd} gop={g} mode={mo} info={i} instance_idx={idx} instance_matches={m}"
L = lambda s="0", g="present", mo="present", i="present", idx=0, m=1: f"GOPX locate status=0x{s} gop={g} mode={mo} info={i} instance_idx={idx} instance_matches={m}"
M = lambda r, soi=36, base=MMIO, n=256: f"GOPX {r} mode mode=0 max_mode=1 sizeofinfo={soi} fb_base=0x{base} fb_bytes={n}"
I = lambda r, ver=0: f"GOPX {r} info version={ver} 8x8 stride_px=8 format=1 masks=0x0,0x0,0x0,0x0"
BAD_C = C(DEV, g="null", mo="na", i="na", idx=-1, m=0)
BAD_L = L(INV, g="null", mo="na", i="na", idx=-1, m=0)
GOOD = [H(), C(), L(), "GOPX identity same_instance=yes",
        M("console"), I("console"), M("locate"), I("locate")]

res = []
def chk(name, cond, detail=""):
    res.append(bool(cond)); print(("PASS" if cond else "FAIL"), name, detail)
def ev(lines): return evaluate(parse(lines))
def reasons(o): return " | ".join(o["identity_gate"]["reasons"])

# ---- identity gate, end-to-end ----
o = ev(GOOD)
chk("good-mmio-reconciled", o["overall"] == "RECONCILED-UNPROVEN"
    and o["identity_gate"]["status"] == "OK" and o["e6_framebuffer"] == [0x4000000, 256]
    and o["screen_usable"] == "unproven" and o["hardware_evidence"] is False, o["overall"])
chk("good-source-column", o["display_row"]["source"]["call_level"]
    == "HandleProtocol(ConsoleOutHandle)"
    and o["display_row"]["source"]["handle_idx"] == 0
    and o["display_row"]["range"] == {"start": 0x4000000, "size": 256, "end": 0x4000100}
    and o["memory_ledger"]["display"]["descriptor"]["efi_type"] == 11)
# the three 7612395106 unclosed points, same shapes as the A-line audit
o = ev([H(DEV, 0, 0, 0, -1), C(idx=-1, m=0), BAD_L,
        "GOPX identity same_instance=unknown", M("console"), I("console")])
chk("G1-handles-failed-hard-reject", o["boot_replay"]["bootvideo"] == "FIELDS-OK"
    and o["overall"] == "REJECT" and "G1" in reasons(o)
    and o["display_row"] is None and o["e6_framebuffer"] == "missing", reasons(o))
o = ev([H(n=2, ok=2), C(m=2), L(m=2), "GOPX identity same_instance=yes",
        M("console"), I("console"), M("locate"), I("locate")])
chk("G2-matches2-hard-reject", o["boot_replay"]["bootvideo"] == "FIELDS-OK"
    and o["overall"] == "REJECT" and "G2" in reasons(o), reasons(o))
o = ev([H(n=2, ok=2, ch=0), C(idx=1), L(idx=0), "GOPX identity same_instance=no",
        M("console"), I("console"), M("locate", base="0", n=0), I("locate")])
chk("G3-idx-mismatch-hard-reject", o["boot_replay"]["bootvideo"] == "FIELDS-OK"
    and o["overall"] == "REJECT" and "G3" in reasons(o), reasons(o))
o = ev([H(n=0, ok=0, ch=-1), C(idx=-1, m=0), BAD_L,
        "GOPX identity same_instance=unknown", M("console"), I("console")])
chk("G1-empty-enumeration", o["overall"] == "REJECT" and "empty" in reasons(o), reasons(o))
o = ev([H(ch=-1), C(idx=-1, m=0), BAD_L, "GOPX identity same_instance=unknown",
        M("console"), I("console")])
chk("G1-selected-not-in-table", o["overall"] == "REJECT" and "not in handle table" in reasons(o), reasons(o))
o = ev([H(ch=-1), C(), L(), "GOPX identity same_instance=yes",
        M("console"), I("console"), M("locate"), I("locate")])
chk("G3-trusted-unlisted", o["overall"] == "REJECT" and "G3" in reasons(o), reasons(o))
o = ev([H(ch=0), BAD_C, L(), "GOPX identity same_instance=unknown",
        M("locate"), I("locate")])
chk("G3-listed-but-untrusted", o["boot_replay"]["selected_route"] == "locate"
    and o["overall"] == "REJECT" and "G3" in reasons(o), reasons(o))
o = ev([H(ch=0), C(INV, hd="null", g="null", mo="na", i="na", idx=-1, m=0), L(),
        "GOPX identity same_instance=unknown", M("locate"), I("locate")])
chk("G3-null-handle-listed", o["overall"] == "REJECT" and "null" in reasons(o), reasons(o))
o = ev([H(n=3, ok=3), C(idx=0), L(idx=1, m=2), "GOPX identity same_instance=no",
        M("console"), I("console"), M("locate", base="0", n=0), I("locate")])
chk("unselected-ambiguous-warning-only", o["overall"] == "RECONCILED-UNPROVEN"
    and any("unselected" in w for w in o["identity_gate"]["warnings"]))
o = ev([H(n=2, ok=1, f=1), C(), L(), "GOPX identity same_instance=yes",
        M("console"), I("console"), M("locate"), I("locate")])
chk("protocol-fail-warning-only", o["overall"] == "RECONCILED-UNPROVEN"
    and any("protocol_fail" in w for w in o["identity_gate"]["warnings"]))
o = ev([H(ch=-1), BAD_C, L(), "GOPX identity same_instance=unknown",
        M("locate"), I("locate")])
chk("locate-selected-good", o["overall"] == "RECONCILED-UNPROVEN"
    and o["display_row"]["source"]["call_level"] == "LocateProtocol")
o = ev([H(NF, 0, 0, 0, -1), BAD_C, L(NF, g="null", mo="na", i="na", idx=-1, m=0),
        "GOPX identity same_instance=unknown"])
chk("no-gop-is-no-display-not-reject", o["overall"] == "NO-DISPLAY"
    and o["boot_replay"]["bootvideo"] == "NO-GOP-VIDEO-ZERO", o["overall"])
o = ev([H(), C(), L(), "GOPX identity same_instance=yes", M("console", soi=35),
        "GOPX console info withheld sizeofinfo<36", M("locate", soi=35),
        "GOPX locate info withheld sizeofinfo<36"])
chk("short-info-carried-unaccepted", o["overall"] == "REJECT"
    and "COMPROMISED-DATA" in reasons(o), reasons(o))
o = ev([H(), C(), L(), "GOPX identity same_instance=yes",
        M("console"), I("console", 9), M("locate"), I("locate", 9)])
chk("version9-anomaly-not-upgraded", o["overall"] == "RECONCILED-UNPROVEN"
    and any("anomalies" in w for w in o["identity_gate"]["warnings"]))
chk("v21-log-rejected", evaluate(pp.Parser(raw, {}).parse())["overall"] == "REJECT")

# ---- memory ledger, end-to-end where the shell allows ----
def fb(base, n=256):
    return ev([H(), C(), L(), "GOPX identity same_instance=yes",
               M("console", base=base, n=n), I("console"),
               M("locate", base=base, n=n), I("locate")])
o = fb("f000000000")
chk("fb-outside-map-unproven", o["boot_replay"]["bootvideo"] == "FIELDS-OK"
    and o["identity_gate"]["status"] == "OK"
    and o["overall"] == "UNPROVEN-FB-OUTSIDE-MEMORY-MAP"
    and o["e6_framebuffer"] == "missing" and o["screen_usable"] == "unproven", o["overall"])
o = fb("48000000")
chk("fb-conventional-unproven", o["overall"] == "UNPROVEN-FB-IN-EfiConventionalMemory", o["overall"])
o = fb("44000000")
chk("fb-boot-services-unproven", o["overall"] == "UNPROVEN-FB-IN-EfiBootServicesData", o["overall"])
o = fb("7ffff80")   # crosses MMIO end 0x8000000
chk("fb-not-in-one-descriptor", o["overall"] == "UNPROVEN-FB-NOT-IN-ONE-DESCRIPTOR", o["overall"])
o = fb("7ff0000", 131072)
chk("declared-spill-warning-e6-withheld", o["overall"] == "RECONCILED-UNPROVEN"
    and o["e6_framebuffer"] == "missing"
    and any("spills" in w for w in o["memory_ledger"]["display"]["warnings"]))

# ---- memory variants on a deepcopy of a real parse ----
base = parse(GOOD)
def mut(fn):
    d = copy.deepcopy(base); fn(d); return evaluate(d)
def fdt(d, nodes, **kw):
    d["fdt_summaries"] = [{"memory_regs": [{"base": 0, "size": 0x10000000}],
                           "reserved_nodes": nodes, **kw}]
SPL = lambda b, s: {"index": 0, "name": "splash_region", "label": "cont_splash_region",
                    "reg": [{"base": b, "size": s}], "alloc": [], "flags": []}
def reserved(d):
    for e in d["memory_map"]["entries_list"]:
        if e["start"] == 0x4000000: e["type"] = 0
o = mut(lambda d: (reserved(d), fdt(d, [SPL(0x4000000, 0x4000000)])))
chk("reserved+splash-tail-conditions", o["overall"] == "RECONCILED-UNPROVEN"
    and o["memory_ledger"]["display"]["splash"]["fully_contains_fb"]
    and "conditions-met" in o["memory_ledger"]["display"]["splash"]["tail_reclaim"]
    and str(24 << 20) in o["memory_ledger"]["display"]["splash"]["tail_reclaim"]
    and o["memory_ledger"]["display"]["in_fdt_memory"])
o = mut(lambda d: (reserved(d), fdt(d, [SPL(0x8000000, 0x1000000)])))
chk("splash-elsewhere-reclaim-only", o["overall"] == "RECONCILED-UNPROVEN"
    and "ineligible" in o["memory_ledger"]["display"]["splash"]["tail_reclaim"])
o = mut(lambda d: (reserved(d), fdt(d, [SPL(0x3fffff0, 0x100)])))
chk("splash-partial-recorded", o["overall"] == "RECONCILED-UNPROVEN"
    and o["memory_ledger"]["display"]["splash"]["partial_overlap"])
o = mut(lambda d: fdt(d, [SPL(0x4000000, 0x4000000)]))   # MMIO, not reserved
chk("mmio-splash-no-tail-reclaim", o["overall"] == "RECONCILED-UNPROVEN"
    and "ineligible" in o["memory_ledger"]["display"]["splash"]["tail_reclaim"])
o = mut(lambda d: d["image"].update(base=0x4000000))
chk("probe-image-conflict", o["overall"] == "UNPROVEN-CROSS-SOURCE-CONFLICT"
    and o["e6_framebuffer"] == "missing", o["memory_ledger"]["display"]["conflicts"])
o = mut(lambda d: fdt(d, [{"index": 0, "name": "ramoops", "reg":
        [{"base": 0x4000000, "size": 0x400000}], "alloc": [], "flags": []}]))
chk("non-splash-reserved-conflict", o["overall"] == "UNPROVEN-CROSS-SOURCE-CONFLICT")
o = mut(lambda d: fdt(d, [], initrd={"start": 0x4000000, "end": 0x4010000}))
chk("initrd-conflict", o["overall"] == "UNPROVEN-CROSS-SOURCE-CONFLICT")
o = mut(lambda d: d["memory_map"]["entries_list"].append(
        dict(d["memory_map"]["entries_list"][-1])))
chk("overlapping-map-not-sound", o["overall"] == "UNPROVEN-MAP-NOT-STRUCTURALLY-SOUND"
    and o["memory_ledger"]["display"]["map_problems"])
def break_map(d):
    d["memory_map"]["entries_list"][0].update(start=0x40000001, type=99, pages=0)
o = mut(break_map)
chk("unaligned-unknown-zero-map", o["overall"] == "UNPROVEN-MAP-NOT-STRUCTURALLY-SOUND"
    and len(o["memory_ledger"]["display"]["map_problems"]) >= 3,
    o["memory_ledger"]["display"]["map_problems"])
o = mut(lambda d: d.update(memory_map="missing"))
chk("no-map-unproven", o["overall"] == "UNPROVEN-NO-MEMORY-MAP"
    and "efi-memory-map" in o["memory_ledger"]["sources_absent"])
o = mut(lambda d: fdt(d, [{"index": 0, "name": "dyn_pool", "reg": [],
                           "alloc": [{"base": 0, "size": 1}], "flags": []}]))
chk("dynamic-pool-row-no-guessed-range", any(
    r["kind"] == "fdt-reserved-dynamic" and r["range"] is None
    for r in o["memory_ledger"]["rows"]) and o["overall"] == "RECONCILED-UNPROVEN")
o = evaluate(copy.deepcopy(base))
kinds = [r["kind"] for r in o["memory_ledger"]["rows"]]
chk("ledger-rows-unified", kinds.count("efi-descriptor") == 37
    and kinds.count("display-framebuffer") == 1 and kinds.count("probe-image") == 1
    and o["memory_ledger"]["display"]["reuse_protection"] == "unproven"
    and o["unproven_always"] == ["fb_write_visible", "panel_lit_backlight",
                                 "persistence_exitbs", "arm_io_node"], f"rows={len(kinds)}")
h = hashlib.sha256((E / "probe_parser_v22_draft.py").read_bytes()).hexdigest()
chk("draft-parser-unchanged", h.startswith("12dcb24bc15b2afd"), h)
print(f"{sum(res)}/{len(res)} PASS first_error="
      f"{'none' if all(res) else res.index(False) + 1}")
sys.exit(0 if all(res) else 1)
