#!/usr/bin/env python3
"""Static checks for the isolated UFS read-only interface draft."""
import pathlib, re, sys
d = pathlib.Path(__file__).parent
h = (d / "yudi_ufs_readonly_interface_draft.h").read_text()
c = (d / "yudi_ufs_readonly_interface_draft.c").read_text()
both = h + c
# strip comments for code-only checks
code = re.sub(r"/\*.*?\*/", "", both, flags=re.S)
checks = [
 ("no-write-member", not re.search(r"\b(write|erase|unmap|rmw)\w*\s*\(", code, re.I)),
 ("no-publication", not re.search(r"registerService|IOMedia|IOService|publish", code)),
 ("no-fixed-disk", "disk_number = 0" not in code and "LUN 0" not in code),
 ("no-pong-geometry", not re.search(r"0x413248|0x75a40ea|SHNGROOT|Pong", code)),
 ("presence-flags", all(k in h for k in ("disk_number_present","geometry_present","target_context_present"))),
 ("missing-explicit", "YUDI_UFS_MISSING" in c),
 ("readonly-gate", "!cap.read_only" in c),
 ("policy-before-read", c.index("YUDI_UFS_POLICY") < c.index("read_blocks_exact(session")),
 ("exact-blocks", "actual != blocks" in c),
 ("failure-zeroes", c.count("memset(out, 0, bytes)") >= 1 and "memset(bounce, 0, bounce_bytes)" in c),
 ("session-no-buffer", not re.search(r"struct yudi_ufs_readonly_session \{[^}]*uint8_t \*", h, re.S)),
 ("no-global-scratch", not re.search(r"^static\s+uint8_t", c, re.M)),
 ("data-independent", not re.search(r"RamBlock|ramblock|Data", code)),
 ("no-stub-success", "weak" not in code),
]
fails = 0
for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1
print(f"TOTAL={len(checks)} FAILS={fails}")
sys.exit(1 if fails else 0)
