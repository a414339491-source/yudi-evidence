#!/usr/bin/env python3
"""Synthetic fixtures only; no real image, hash, UUID or device value."""
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path
TOOL = Path(__file__).with_name("intake_gate.py")
fails = 0
def ck(name, ok):
    global fails
    print(name, "PASS" if ok else "FAIL"); fails += 0 if ok else 1
with tempfile.TemporaryDirectory() as t:
    t = Path(t); rec = t/"records"; (rec/"OS").mkdir(parents=True)
    data = b"SYNTHETIC" * 1000  # 9000 B, 3 blocks
    (t/"os.bin").write_bytes(data); (t/"os.vroot").write_bytes(b"fake")
    (rec/"OS"/"verification.json").write_text(json.dumps({
        "image_bytes": len(data), "blocks_verified": 3,
        "image_sha256": hashlib.sha256(data).hexdigest(),
        "host_only": True, "boot_root_authenticated": False}))
    def run(*extra):
        return subprocess.run([sys.executable, str(TOOL), "--records", str(rec),
            "--windows", "OS", *extra], capture_output=True, text=True)
    r = run("--candidate", f"OS={t}/os.bin")
    ck("no approval ref refuses rc=3, candidate not opened", r.returncode == 3 and "not opened" in r.stdout)
    r = run("--approval-ref", "SYNTHETIC-TEST", "--candidate", f"OS={t}/os.bin")
    ck("identity match but vroot missing rc=2", r.returncode == 2 and "sha_ok=True" in r.stdout)
    ck("no hash value printed", hashlib.sha256(data).hexdigest() not in r.stdout)
    r = run("--approval-ref", "SYNTHETIC-TEST", "--candidate", f"OS={t}/os.bin",
            "--vroot", f"OS={t}/os.vroot")
    ck("vroot present still UNVERIFIED rc=2, never boot-cleared",
       r.returncode == 2 and "UNVERIFIED" in r.stdout and "DO NOT BOOT" in r.stdout)
    bad = bytearray(data); bad[0] ^= 1; (t/"bad.bin").write_bytes(bytes(bad))
    r = run("--approval-ref", "SYNTHETIC-TEST", "--candidate", f"OS={t}/bad.bin")
    ck("same-size wrong bytes rc=1", r.returncode == 1 and "sha_ok=False" in r.stdout)
    (t/"short.bin").write_bytes(data[:-1])
    r = run("--approval-ref", "SYNTHETIC-TEST", "--candidate", f"OS={t}/short.bin")
    ck("truncated rc=1", r.returncode == 1 and "size_ok=False" in r.stdout)
    r = subprocess.run([sys.executable, str(TOOL), "--records", str(rec),
        "--windows", "App", "--approval-ref", "SYNTHETIC-TEST"],
        capture_output=True, text=True)
    ck("window set without OS refused rc=3", r.returncode == 3)
    r = run("--approval-ref", "SYNTHETIC-TEST")
    ck("candidate missing rc=2", r.returncode == 2 and "candidate MISSING" in r.stdout)
print("ALL 8/8" if not fails else f"FAILURES {fails}")
sys.exit(1 if fails else 0)
