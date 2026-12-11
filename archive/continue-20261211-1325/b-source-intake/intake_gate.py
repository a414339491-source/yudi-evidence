#!/usr/bin/env python3
"""Offline intake identity gate for same-version system-volume candidates.

Downloads nothing, copies nothing, adopts no trust anchor, verifies no
signature, and can never clear boot. It only compares candidate size and
streamed SHA-256 against local verification records, printing booleans and
sizes (never hash/UUID values). Without an explicit approval reference
recorded by the coordinator it refuses before opening any candidate.
A .vroot file's mere presence is reported as format-unverified; this tool
does not know or guess that format.
Exit: 3 no approval ref / bad usage, 2 incomplete or unverified, 1 mismatch,
0 identity match for every requested window AND no unverified item.
(0 is unreachable while .vroot format is unverified, by design.)
"""
import argparse, hashlib, json, sys
from pathlib import Path

def parse_kv(items):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise ValueError(f"expected WINDOW=PATH, got {it!r}")
        k, v = it.split("=", 1)
        out[k] = Path(v)
    return out

def stream_sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True, help="dir containing WINDOW/verification.json")
    ap.add_argument("--windows", required=True, help="comma list; caller chooses, tool does not decide the set")
    ap.add_argument("--candidate", action="append", default=[])
    ap.add_argument("--vroot", action="append", default=[])
    ap.add_argument("--approval-ref", default="", help="coordinator-recorded Tom approval reference; a flag alone is not approval")
    a = ap.parse_args()
    if not a.approval_ref.strip():
        print("REFUSED no approval reference recorded; candidates not opened")
        return 3
    windows = [w for w in a.windows.split(",") if w]
    if "OS" not in windows:
        print("REFUSED window set must include OS")
        return 3
    try:
        cand, vroot = parse_kv(a.candidate), parse_kv(a.vroot)
    except ValueError as e:
        print("REFUSED", e); return 3
    records = Path(a.records)
    mismatch = incomplete = False
    for w in windows:
        rp = records / w / "verification.json"
        if not rp.is_file():
            print(f"{w} record MISSING"); incomplete = True; continue
        d = json.loads(rp.read_text())
        arith = d.get("blocks_verified") == (d["image_bytes"] + 4095) // 4096
        print(f"{w} record image_bytes={d['image_bytes']} blocks={d.get('blocks_verified')} "
              f"arith_ok={arith} host_only={d.get('host_only')} "
              f"boot_auth={d.get('boot_root_authenticated')}")
        if not arith:
            mismatch = True
        p = cand.get(w)
        if p is None or not p.is_file():
            print(f"{w} candidate MISSING"); incomplete = True
        else:
            size_ok = p.stat().st_size == d["image_bytes"]
            sha_ok = size_ok and stream_sha256(p) == d["image_sha256"]
            print(f"{w} candidate size={p.stat().st_size} size_ok={size_ok} sha_ok={sha_ok}")
            if not (size_ok and sha_ok):
                mismatch = True
        v = vroot.get(w)
        if v is None or not v.is_file() or v.stat().st_size == 0:
            print(f"{w} vroot MISSING"); incomplete = True
        else:
            print(f"{w} vroot present size={v.stat().st_size} format=UNVERIFIED")
            incomplete = True  # presence never verifies blocks
    print("VERDICT identity-only; trust anchor not adopted, signature not "
          "reverified, boot NOT cleared, DO NOT BOOT")
    if mismatch:
        return 1
    return 2 if incomplete else 0

if __name__ == "__main__":
    sys.exit(main())
