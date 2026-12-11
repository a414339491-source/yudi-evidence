#!/usr/bin/env python3
"""Offline read-only check, plaintext in-case material only.
Does NOT open/list/extract any archive; does NOT read signature-related patches
(only native-dt-panic-region.patch and bcm2837-machine-config.patch by name)."""
import pathlib, re, sys
P = pathlib.Path.home() / "workspace/yudi-prep"
n = ok = 0; first = None
def t(name, cond):
    global n, ok, first; n += 1; ok += bool(cond)
    if not cond and first is None: first = name
    print(f"{'PASS' if cond else 'FAIL'} {name}")
def s(p): return (P / p).read_text(errors="replace")

# unpacked tree: no pe_init file by name (filenames only)
files = [f for f in P.rglob("*") if f.is_file()]
print(f"info unpacked_files={len(files)}")
t("no unpacked pe_init* file", not [f for f in files if "pe_init" in f.name])
arc = P / "headertars/xnu-public-headers-xnu-12377.121.6.tar.gz"
t("same-pin archive exists (stat only, not opened here)", arc.is_file() and arc.stat().st_size == 18026277)

patch = s("ship/core/patches/xnu-12377/native-dt-panic-region.patch")
t("patch target pexpert/arm/pe_init.c", "b/pexpert/arm/pe_init.c" in patch)
t("patch: reg 2 elements, chosen 1, header guards",
  "size != 2 * sizeof(*reg_prop)" in patch and "size != sizeof(*panic_region_length)" in patch
  and patch.count("sizeof(struct embedded_panic_header)") >= 3)
t("patch: NO node lookup/name (item1 missing in patch)",
  "pram" not in patch and "SecureDTLookup" not in patch and "DTLookup" not in patch)
t("patch: NO element width/endianness (item2 missing)",
  not re.search(r"uint(32|64)|u_int(32|64)|OSRead|endian|uintptr_t \*", patch))
t("patch: NO header struct definition (item3 missing)", "struct embedded_panic_header {" not in patch)
t("patch: fixed branch guarded by PLATFORM macro", "defined(PLATFORM_PANIC_LOG_PADDR)" in patch)

bl = s("ship/core/scripts/build-xnu-4k-baseline.sh")
t("baseline MACHINE_CONFIGS=BCM2837", "MACHINE_CONFIGS=BCM2837" in bl)
t("baseline panic switch 0/1, pe_init.o only",
  "XNU_DT_PANIC_REGION must be 0 or 1" in bl and "pe_init.o_CFLAGS_ADD=-DXNU_DT_PANIC_REGION" in bl)
bcm = s("ship/core/patches/xnu-12377/bcm2837-machine-config.patch")
t("BCM2837.h defines PLATFORM_PANIC_LOG_DISABLED", "+#define PLATFORM_PANIC_LOG_DISABLED" in bcm)
t("BCM patch defines NO PLATFORM_PANIC_LOG_PADDR", "#define PLATFORM_PANIC_LOG_PADDR" not in bcm)
rec = s("ship/core/docs/.vitepress/device-records/fuxi-xrc111.toml")
t("conflicting older secondary: BCM2837 PADDR 0x3C0FC000 mapped (other board/kernel)",
  "PLATFORM_PANIC_LOG_PADDR 0x3C0FC000" in rec)
series = s("ship/core/profiles/arch/arm64e/patches/xnu/series")
t("arm64e series has bcm L1 + panic patch", "bcm2837-machine-config.patch" in series and "native-dt-panic-region.patch" in series)

dt = s("ship/core/scripts/unixnu/devicetree.py")
t("generator: no pram/ramoops/embedded-panic", not re.search(r"pram|ramoops|embedded-panic", dt))
roots = re.findall(r"children(?:\.append\(node\(| = \[node\()'([a-z-]+)'", dt)
print(f"info generator_root_children={roots}")
t("generator root children fixed set (no generic root node)",
  roots == ["chosen", "cpus", "psci", "arm-io"] and "for name in ('defaults', 'options', 'product', 'buttons')" in dt)
t("hardware reg would be <QQ under arm-io, base-subtracted (not /pram reg)",
  "struct.pack('<QQ', *pair)" in dt and "physical(entry.parent, address, size) - base" in dt)
t("chosen typed props possible generically (u32/u64/bytes) but unbound",
  "PROPERTY_TYPES = ('string', 'strings', 'u32', 'u64', 'bytes')" in dt)
scripts = P / "ship/core/scripts"
py = [f for f in scripts.rglob("*") if f.is_file() and f.suffix in (".py", ".sh")]
print(f"info scripts_py_sh={len(py)}")
t("scripts 0 pram/embedded-panic hits",
  not any(re.search(r"pram|embedded-panic", f.read_text(errors="replace")) for f in py))
t("other-board doc: generator emits no /pram (reference)",
  "emits no /pram node" in s("ship/core/docs/devices/dby-w09.md"))
t("yudi ADT draft: no pram/embedded-panic",
  not re.search(r"pram|embedded-panic", s("adt-static-20261211/yudi-adt-draft.dts.in")))

draft = (pathlib.Path(__file__).parent / "panic-wiring-draft-v2.txt").read_text()
t("v2 draft not applied, 6 hard gates", "NOT APPLIED" in draft and draft.count("HARD_GATE") == 6)
t("v2 draft 0/4 consumer items closed", "consumer_items_closed = 0/4" in draft)
print(f"summary ran={n} pass={ok} fail={n-ok} first_error={first}")
sys.exit(0 if ok == n else 1)
