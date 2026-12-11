#!/usr/bin/env python3
"""E checks: identity-table census + low-io consumer/duplicate audit.
Read-only over in-case files; compiles audit harness against ORIGINAL
yudi_low_io.c into /tmp. No device, no identity values beyond in-case
static table rows already on file."""
import csv, pathlib, re, subprocess, sys
H = pathlib.Path.home(); Y = H/"workspace/yudi-prep"; D = Y/"cont-batch-20261211-1239"
fails = []
def ck(c, n):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)

rows = list(csv.DictReader(open(Y/"adt-static-20261211/adt-static-table.tsv"), delimiter="\t"))
from collections import Counter
c = Counter(r["tier"] for r in rows)
print("adt-static-table rows", len(rows), dict(c))
ck(len(rows)==52 and c=={"F":24,"R":10,"M":18}, "table 52 = F24/R10/M18 as reported")
by = {r["id"]: r for r in rows}
for i in ("F01","F02","F03","R01","R02","R07","M01","M02","M07","M08","M10","M11","M12"):
    r = by[i]
    item, val = (r["item"], r["value_or_gap"]) if i != "R07" else ("other-board candidate (value not restated)", "reference only, never write")
    print(f'{i} {r["tier"]} {item} | {val}')
ck(by["F01"]["tier"]=="F" and "Yudi" in by["F01"]["value_or_gap"], "F01 model static F")
ck(by["F02"]["value_or_gap"].startswith("qcom,cape"), "F02 compatible is SoC/MTP generic, not yudi-unique")
ck(by["M01"]["tier"]=="M" and by["M02"]["tier"]=="M", "M01 unique / M02 chip_id hard-missing")
ck(by["R07"]["tier"]=="R", "R07 other-board candidate reference-only")
ck(by["M07"]["tier"]=="M" and by["R01"]["tier"]=="R", "ABL selection M, base tree R (runtime board unproven)")

# No caller of the low-io API outside its own batch (consumer = planned, not live)
hits = []
for p in Y.rglob("*"):
    if p.suffix in (".c",".h",".cpp") and "adt-probe-batch2" not in str(p) and "cont-batch-20261211-1239" not in str(p):
        try: t = p.read_text(errors="ignore")
        except OSError: continue
        if "yudi_low_map" in t or "yudi_low_windows" in t: hits.append(str(p))
print("external yudi_low_map/windows callers:", hits)
ck(hits == [], "0 callers outside batch2: no live consumer wired to low-io")

# Duplicate address definitions = parallel paths bypassing the gate
dups = {
 "ufs gcc/clkref": (Y/"ufs-provider-20261211/yudi_ufs_board_values.c", r"0x00187000|0x0019c000"),
 "se13 base/vote": (Y/"keyboard-se13-20261211/se13_clock.h", r"0x000a94000|0x62008"),
 "keyboard se13":  (Y/"keyboard-main-20261211/driver-v2/yudi_keyboard.h", r"0xa94000"),
}
for n,(p,pat) in dups.items():
    found = re.findall(pat, p.read_text(errors="ignore"))
    print("dup", n, p.name, found); ck(bool(found), f"parallel definition exists: {n}")

# LiuqinTouch gate is metadata equality, not model/compatible
lt = (Y/"darwinboot-src/src/device/drivers/LiuqinTouch/liuqin_nvt.c").read_text(errors="ignore")
seg = lt[lt.index("configuration(void)"):lt.index("configuration(void)")+900]
ck("spi-base" in seg and "model" not in seg and "compatible" not in seg,
   "Liuqin exact-match = ADT metadata values, no model/compatible check")

# Compile+run audit harness against original source
r = subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror",
    f"-I{Y/'adt-probe-batch2-20261211'}", str(D/"e-low-io-audit-test.c"),
    str(Y/"adt-probe-batch2-20261211/yudi_low_io.c"), "-o","/tmp/e-low-io-audit"],
    capture_output=True, text=True)
print(r.stdout, r.stderr); ck(r.returncode==0, "audit harness builds -Werror")
r = subprocess.run(["/tmp/e-low-io-audit"], capture_output=True, text=True)
print(r.stdout, r.stderr); ck(r.returncode==0, "audit harness all passed")
print("FAILS", fails); sys.exit(1 if fails else 0)
