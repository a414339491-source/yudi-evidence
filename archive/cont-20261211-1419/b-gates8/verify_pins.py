#!/usr/bin/env python3
"""只读复算 pins.tsv 11件字节+SHA-256(相对 yudi-prep)。"""
import csv, hashlib, sys
from pathlib import Path
here = Path(__file__).parent; base = here.parents[1]
rows = list(csv.DictReader((here/"pins.tsv").open(), delimiter="\t"))
ok = 0
for r in rows:
    f = base / r["path_relative_to_yudi-prep"]; d = f.read_bytes() if f.is_file() else b""
    good = f.is_file() and len(d) == int(r["bytes"]) and hashlib.sha256(d).hexdigest() == r["sha256"]
    ok += good; print(("PASS " if good else "FAIL ") + r["item"])
print(f"summary ran={len(rows)} pass={ok} fail={len(rows)-ok}")
sys.exit(0 if ok == len(rows) else 1)
