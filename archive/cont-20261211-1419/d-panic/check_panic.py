#!/usr/bin/env python3
"""Offline check. Reads ONLY: the released single extracted pe_init.c, the
in-case patch/baseline/generator plaintext, draft v3, and hashes the archive
file bytes (does not list/extract/read any other archive member). Executes
no archive code. Synthetic values are marked synthetic."""
import hashlib, pathlib, re, struct, sys
D = pathlib.Path(__file__).parent
P = pathlib.Path.home() / "workspace/yudi-prep"
n = ok = 0; first = None
def t(name, cond):
    global n, ok, first; n += 1; ok += bool(cond)
    if not cond and first is None: first = name
    print(f"{'PASS' if cond else 'FAIL'} {name}")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

arc = P / "headertars/xnu-public-headers-xnu-12377.121.6.tar.gz"
t("archive size 18026277", arc.stat().st_size == 18026277)
t("archive sha256 = in-case 3898466e...",
  sha(arc) == "3898466e5f4ba16c6e2ea291987e097792349a0b34dda89191c4b5e8da29118c")
src = (D / "pe_init.c").read_text(); L = src.splitlines()
t("pe_init.c 28479B 960 lines sha e8dc60fa...",
  (D/"pe_init.c").stat().st_size == 28479 and len(L) == 960 and
  sha(D/"pe_init.c") == "e8dc60fafb6bcf407ceaf3ec8a6ed6237d5d927d57b87827a09136a67d6482eb")
def line(no, s): return s in L[no-1]
t("L23 includes board_config.h", line(23, "#include <pexpert/arm64/board_config.h>"))
t("L131 ifdef PADDR only", line(131, "#ifdef PLATFORM_PANIC_LOG_PADDR"))
t("L138 reg_prop uintptr_t", line(138, "uintptr_t const *reg_prop;"))
t("L139 panic_region_length uint32_t", line(139, "uint32_t const *panic_region_length;"))
t("L157 lookup literal pram no slash", line(157, 'SecureDTLookupEntry(0, "pram", &entry)'))
t("L165 /chosen with slash", line(165, 'SecureDTLookupEntry(0, "/chosen", &chosen)'))
t("L169 embedded-panic-log-size", line(169, '"embedded-panic-log-size"'))
t("L173 map reg[0] x chosen size", line(173, "ml_io_map_wcomb(reg_prop[0], panic_region_length[0])"))
t("L177 gPanicSize = chosen size", line(177, "gPanicSize = panic_region_length[0];"))
t("L196-199 SHMC early return", line(196, "'SHMC'") and line(198, "return;"))
t("L202-204 BTRC early return", line(202, "'BTRC'") and line(203, "return;"))
t("L209-211 prior panic printf only, falls through",
  line(209, "EMBEDDED_PANIC_MAGIC") and "return" not in "".join(L[208:212]))
t("L214-215 CleanPoC + bzero whole gPanicSize",
  line(214, "CleanPoC_DcacheRegion_Force(gPanicBase, gPanicSize)") and
  line(215, "bzero((void *)gPanicBase, gPanicSize)"))
t("L553 called from PE_create_console L547", line(553, "check_for_panic_log();") and line(547, "PE_create_console"))
t("item3: struct never defined in file", not re.search(r"struct embedded_panic_header\s*\{", src))
t("item4: no #define/#undef PLATFORM_PANIC, no DISABLED mention",
  not re.search(r"#(define|undef)\s+PLATFORM_PANIC", src) and "PLATFORM_PANIC_LOG_DISABLED" not in src)
t("no byte-swap/OSRead/endian conversion in file",
  not re.search(r"OSRead|endian|bswap|__builtin_bswap", src))
patch = (P/"ship/core/patches/xnu-12377/native-dt-panic-region.patch").read_text()
t("patch guards 2*sizeof / 1*sizeof / null map",
  "2 * sizeof(*reg_prop)" in patch and "sizeof(*panic_region_length)" in patch and "if (!gPanicBase)" in patch)
bl = (P/"ship/core/scripts/build-xnu-4k-baseline.sh").read_text()
t("baseline ARCH_CONFIGS=ARM64 + BCM2837", "ARCH_CONFIGS=ARM64" in bl and "MACHINE_CONFIGS=BCM2837" in bl)

# Synthetic consumer replica (header size is a SYNTHETIC input, not a claim)
def consumer(reg_bytes, size_bytes, hdr):
    if len(reg_bytes) != 16: return None
    r0, r1 = struct.unpack("<QQ", reg_bytes)
    if not r0 or r1 < hdr or r0 > 2**64-1-r1: return None
    if len(size_bytes) != 4: return None
    (v,) = struct.unpack("<I", size_bytes)
    if v < hdr or v > r1: return None
    return (r0, v)  # mapped AND cleared span [r0, r0+v)
H = 256  # synthetic only
t("synthetic good <QQ+<I accepted, cleared=chosen not reg[1]",
  consumer(struct.pack("<QQ", 0xA7000000, 0x400000), struct.pack("<I", 0x80000), H) == (0xA7000000, 0x80000))
t("synthetic chosen>reg[1] rejected",
  consumer(struct.pack("<QQ", 0xA7000000, 0x400000), struct.pack("<I", 0x500000), H) is None)
t("synthetic chosen<header rejected",
  consumer(struct.pack("<QQ", 0xA7000000, 0x400000), struct.pack("<I", 128), H) is None)
linux4 = struct.pack("<IIII", 0, 0xA7000000, 0, 0x400000)
t("TRAP Linux 4-cell is also 16B (length guard blind)", len(linux4) == 16)
r = consumer(linux4, struct.pack("<I", 0x80000), H)
print(f"info linux4cell_decoded={r and (hex(r[0]), hex(r[1]))}")
t("TRAP Linux 4-cell passes guards at WRONG base", r is not None and r[0] != 0xA7000000)
t("synthetic BE <QQ wrong base", struct.unpack("<QQ", struct.pack(">QQ", 0xA7000000, 0x400000))[0] != 0xA7000000)

draft = (D/"panic-wiring-draft-v3.txt").read_text()
t("v3 not applied, 2/4, 6 gates, ramoops unqualified",
  "NOT APPLIED" in draft and "consumer_items_closed = 2/4" in draft
  and draft.count("HARD_GATE") == 6 and "UNQUALIFIED" in draft)
print(f"summary ran={n} pass={ok} fail={n-ok} first_error={first}")
sys.exit(0 if ok == n else 1)
