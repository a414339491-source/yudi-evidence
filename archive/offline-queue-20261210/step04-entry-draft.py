#!/usr/bin/env python3
"""Draft step-04 entry: original config assertions + frozen dual-file UUID readback.

Draft only; synthetic self-tests do not count as formal step-04 passage.
The frozen readback script is invoked unchanged and its nonzero exit propagates.
"""
import argparse, re, subprocess, sys
from pathlib import Path

UUID_RE = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")

def assignments(text, key):
    pat = re.compile(rf'^\s*(?:CONFIG_)?{re.escape(key)}\s*=\s*(.+?)\s*$', re.M)
    return [v.strip().strip('"') for v in pat.findall(text)]

def fail(msg):
    print(f"config: FAIL: {msg}", file=sys.stderr); return False

def check_config(defconfig, merged, expected):
    ok = True
    d, m = defconfig.read_text(), merged.read_text()
    vals = assignments(d, "XNU_OWNER_DATA_VOLUME_UUID")
    if len(vals) != 1 or vals[0].lower() != expected.lower():
        ok = fail(f"defconfig UUID assignments={vals!r}, want exactly frozen value")
    for key in ("XNU_OWNER_DATA_MOUNT", "XNU_NATIVE_RAM_BLOCK", "XNU_NATIVE_AES"):
        if assignments(d, key) != ["y"]:
            ok = fail(f"defconfig {key}={assignments(d,key)!r}, want [y]")
    if "OWNER_DATA_UFS" in d:
        ok = fail("defconfig contains OWNER_DATA_UFS")
    uuids = UUID_RE.findall(m)
    if not uuids or any(u.lower() != expected.lower() for u in uuids):
        ok = fail(f"merged config UUIDs={uuids!r}")
    for key in ("XNU_OWNER_DATA_MOUNT", "XNU_NATIVE_RAM_BLOCK"):
        vals = assignments(m, key)
        if not vals or any(v.lower() not in ("y", "1", "true") for v in vals):
            ok = fail(f"merged {key}={vals!r}, want enabled")
    if ok:
        print("config: PASS: original defconfig and merged-config assertions")
    return ok

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected-uuid", required=True)
    p.add_argument("--defconfig", type=Path, required=True)
    p.add_argument("--merged-config", type=Path, required=True)
    p.add_argument("--native", type=Path, required=True)
    p.add_argument("--fileset", type=Path, required=True)
    p.add_argument("--step04-script", type=Path, required=True,
                   help="frozen tools/step04-uuid-readback.py, invoked unchanged")
    a = p.parse_args()
    if not check_config(a.defconfig, a.merged_config, a.expected_uuid):
        return 1
    r = subprocess.run([sys.executable, str(a.step04_script),
                        "--expected-uuid", a.expected_uuid,
                        "--native", str(a.native), "--fileset", str(a.fileset)])
    return r.returncode

if __name__ == "__main__":
    sys.exit(main())
