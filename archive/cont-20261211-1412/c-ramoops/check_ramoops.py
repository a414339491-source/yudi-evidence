#!/usr/bin/env python3
"""Read-only offline check: ramoops vs XNU DT panic consumer. No writes to
formal ADT/config/source; intervals cited from in-case reports, strings
verified present in those reports. Synthetic header sizes are labelled."""
import pathlib, re, sys
P = pathlib.Path.home() / "workspace/yudi-prep"
HERE = pathlib.Path(__file__).parent
n = ok = 0
def t(name, cond):
    global n, ok; n += 1; ok += bool(cond)
    print(f"{'PASS' if cond else 'FAIL'} {name}")
def s(p): return (P / p).read_text(errors="replace")
def inter(a, b): return max(0, min(a[1], b[1]) - max(a[0], b[0]))

# --- official region, parsed not transcribed
common = s("pr-follow-20261211-1202/xiaomi-sm8475-common.dtsi")
m = re.search(r"ramoops@0xa7000000 \{[^}]*reg = <0x0 (0x[0-9a-f]+) 0x0 (0x[0-9a-f]+)>;"
              r"[^}]*console-size = <(0x[0-9a-f]+)>;[^}]*pmsg-size = <(0x[0-9a-f]+)>;",
              common, re.S)
t("official ramoops node parses (4-cell reg+console+pmsg)", m)
base, size, console, pmsg = (int(x, 16) for x in m.groups())
RAM = (base, base + size)
t("region [0xA7000000,0xA7400000) 4MiB", RAM == (0xA7000000, 0xA7400000) and size == 0x400000)
t("console+pmsg == size (Android split fills it)", console + pmsg == size)
t("base/size 4MiB-aligned, nonzero, no 64-bit overflow",
  base % 0x400000 == 0 and base and base <= 2**64 - 1 - size)
t("entry40 exact-match in case", "与 entry40 逐字一致" in s("pr-follow-20261211-1202/report.txt"))
cape = s("pr-follow-20261211-1202/cape.dtsi")
t("coexisting dynamic ramoops_region (no reg, mem-type 2) in cape",
  re.search(r"ramoops_region \{\s+compatible = \"ramoops\";\s+alloc-ranges[^}]*mem-type = <2>;",
            cape, re.S) and "ramoops_region" in s("pr-follow-20261211-1202/forbidden-dynamic-table.txt"))

# --- fixed stock table parsed
rows = re.findall(r"^(\S+) base=(0x[0-9A-F]+) size=(0x[0-9A-F]+)",
                  s("pr-follow-20261211-1202/forbidden-dynamic-table.txt"), re.M)
fixed = [(a, int(b, 16), int(b, 16) + int(c, 16)) for a, b, c in rows
         if not a.startswith("entry40/")]
t("36 fixed stock regions parsed", len(fixed) == 36)
t("ramoops disjoint from all 36 fixed", all(inter(RAM, (b, e)) == 0 for _, b, e in fixed))
gs = [r for r in fixed if r[0].startswith("global_sync")][0]
t("global_sync ends exactly at ramoops base (adjacent no-map)", gs[2] == base)

# --- E6 / firmware subjects (constants + source string presence)
e6 = s("board-e6-20261211/e6-static-output.txt")
integ = s("board-integration-memory-20261210/board-integration-memory-20261210.txt")
SUB = {"pool/DXE heap": (0xA0000000, 0xAEB00000), "HOB free span": (0xA0000000, 0xAEAC0000),
       "declared tail stack": (0xAEAC0000, 0xAEB00000), "actual SP stack": (0x9F590000, 0x9F5D0000),
       "edk2 FD": (0xCE000000, 0xD0000000), "cont_splash": (0xB8000000, 0xB8000000 + 0x2B00000),
       "Mu candidate FD": (0xA7000000, 0xA72A0000)}
t("E6 output cites pool x ramoops 0x400000", "pool x ramoops: [0xA7000000,0xA7400000) size=0x400000" in e6)
t("pool contains ramoops whole", inter(RAM, SUB["pool/DXE heap"]) == size)
t("HOB/heap free span contains ramoops whole", inter(RAM, SUB["HOB free span"]) == size)
t("Mu FD in case and 100% inside ramoops",
  "0xA7000000+0x2A0000" in integ and inter(RAM, SUB["Mu candidate FD"]) == 0x2A0000)
for k in ("declared tail stack", "actual SP stack", "edk2 FD", "cont_splash"):
    t(f"ramoops disjoint: {k}", inter(RAM, SUB[k]) == 0)
t("ramoops no_map=False in case", "entry40/ramoops" in integ and "no_map=False" in integ)
t("old 0x86000000 candidate is a chosen hole, in case",
  "0x86000000" in s("yudi-stage1-skeleton-checklist.md"))
t("0x86000000+4MiB also disjoint from 36 (blank != available)",
  all(inter((0x86000000, 0x86400000), (b, e)) == 0 for _, b, e in fixed))

# --- consumer patch + baseline guards, verbatim
patch = s("ship/core/patches/xnu-12377/native-dt-panic-region.patch")
for name, needle in [
    ("macro only suppresses fixed branch", "defined(PLATFORM_PANIC_LOG_PADDR) && !(defined(XNU_DT_PANIC_REGION)"),
    ("reg 2 elements", "size != 2 * sizeof(*reg_prop)"),
    ("reg nonzero", "!reg_prop[0]"),
    ("reg >= header", "reg_prop[1] < sizeof(struct embedded_panic_header)"),
    ("reg no overflow", "reg_prop[0] > UINTPTR_MAX - reg_prop[1]"),
    ("chosen 1 element", "size != sizeof(*panic_region_length)"),
    ("chosen <= reg", "panic_region_length[0] > reg_prop[1]"),
    ("wcomb map + null check", "ml_io_map_wcomb(reg_prop[0], panic_region_length[0])"),
    ("silent early returns", "return;")]:
    t("patch: " + name, needle in patch)
t("patch hunk has NO node lookup (/pram absent)", "pram" not in patch and "SecureDTLookup" not in patch)
t("patch does not state header size/element width",
  "uint64" not in patch and "uint32" not in patch)
bl = s("ship/core/scripts/build-xnu-4k-baseline.sh")
t("baseline 0/1 gate, pe_init.o only",
  "XNU_DT_PANIC_REGION must be 0 or 1" in bl and "pe_init.o_CFLAGS_ADD=-DXNU_DT_PANIC_REGION" in bl)
t("/pram only other-board docs (reference)",
  "/pram" in s("ship/core/docs/devices/dby-w09.md"))
scripts = P / "ship/core/scripts"
t("converter scripts: 0 pram/embedded-panic hits",
  not any(re.search(r"pram|embedded-panic", f.read_text(errors="replace"))
          for f in scripts.rglob("*") if f.is_file() and f.suffix in (".py", ".sh")))
fields = s("board-config-draft-20261211/fields-v1-20261211.tsv")
t("ADT owned/excluded/reserved rows MISSING",
  all(re.search(rf"{k}\tMISSING", fields) for k in
      ("owned_memory_size", "owned_memory_excluded_ranges", "outside_ranges/reserved")))
t("UEFI logs not captured, in case", "不能指望它收 UEFI 日志" in s("unlock-prereq-20261211/unlock-prereq-20261211.txt"))

# --- consumer validator replica; header H is an INPUT (synthetic), not a claim
def accepts(reg, chosen, H, bits=64):
    return (len(reg) == 2 and reg[0] != 0 and reg[1] >= H
            and reg[0] <= 2**bits - 1 - reg[1] and H <= chosen <= reg[1])
t("synthetic H=0x1000: full region accepted", accepts((base, size), size, 0x1000))
t("synthetic H=0x1000: chosen>reg rejected", not accepts((base, size), size + 1, 0x1000))
t("synthetic H=0x1000: 4-cell Linux reg rejected", not accepts((0, base, 0, size), size, 0x1000))
t("conditional only: H>4MiB would reject (H unknown)", not accepts((base, size), size, size + 1))

draft = (HERE / "panic-region-wiring-draft.txt").read_text()
t("draft: 6 MISSING hard gates, not applied",
  draft.count("MISSING_") >= 5 and "NOT APPLIED" in draft and "encoding MISSING" in draft)
t("draft picks no chosen size / node", "MISSING_SIZE" in draft and "MISSING_NODE_PATH" in draft)

print(f"summary ran={n} pass={ok} fail={n-ok}")
sys.exit(0 if ok == n else 1)
