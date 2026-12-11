#!/usr/bin/env python3
"""Synthetic fixtures only; no real device values."""
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from offline_tools import getvar_diff, load_template_json, manifest

TPL = {"entry_count": 7, "unique_labels": 5, "partitions": [
    {"lun": 0, "label": "persist", "template_bytes": 67108864},
    {"lun": 0, "label": "super", "template_bytes": 11811160064},
    {"lun": 0, "label": "userdata", "template_bytes": 0},
    {"lun": 4, "label": "boot_a", "template_bytes": 201326592},
    {"lun": 0, "label": "PrimaryGPT", "template_bytes": 24576},
    {"lun": 1, "label": "PrimaryGPT", "template_bytes": 24576},
    {"lun": 4, "label": "PrimaryGPT", "template_bytes": 24576}]}
# entry_count/unique above are deliberately consistent: 7 entries, 5 labels
pre = """(bootloader) product: yudi
(bootloader) anti: 1
(bootloader) unlocked: no
(bootloader) serialno: [REDACTED]
(bootloader) partition-size:persist: 0x4000000
(bootloader) partition-size:super: 0x2C0001000
(bootloader) partition-size:userdata: 123456789
(bootloader) partition-size:PrimaryGPT: 24576
(bootloader) partition-size:mystery: 4096
"""
t = load_template_json(json.dumps(TPL))
o = getvar_diff(pre, template=t)
assert "SYNTHETIC-FAKE" not in o and "sensitive_lines_dropped=1" in o, o
assert "factory template entries=7 unique_labels=5" in o
assert "part persist" in o and "template=67108864 LUN0 SAME" in o
assert "DIFFERENT(record only" in o                      # synthetic super
assert "template=0 LUN0 NOT_COMPARED" in o               # userdata zero
assert "DUPLICATE_LABEL entries=3" in o and "NOT_COMPARED(label alone" in o
assert "template=not-in-template(record only" in o       # mystery
assert "absent from getvar partition-size (1/5" in o and "'boot_a'" in o
assert "not in template (1): ['mystery']" in o
# legacy three-value fallback unchanged
o2 = getvar_diff(pre)
assert "template=67108864 SAME" in o2 and "factory template entries" not in o2
# bad templates refused
for bad in ('{}', json.dumps({**TPL, "entry_count": 99}),
            json.dumps({**TPL, "unique_labels": 99}),
            json.dumps({"partitions": [{"lun": 0, "label": "x", "template_bytes": -1}]})):
    try:
        load_template_json(bad); raise AssertionError("bad template accepted")
    except ValueError:
        pass
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d/"tpl.json").write_text(json.dumps(TPL)); (d/"pre.txt").write_text(pre)
    (d/"a.txt").write_bytes(b"abc")
    tool = str(Path(__file__).parent/"offline_tools.py")
    r = lambda *x: subprocess.run([sys.executable, tool, *x], capture_output=True, text=True)
    ok = r("getvar-diff", "--template", str(d/"tpl.json"), str(d/"pre.txt"))
    assert ok.returncode == 0 and "NOT_COMPARED" in ok.stdout, ok
    (d/"bad.json").write_text("{}")
    assert r("getvar-diff", "--template", str(d/"bad.json"), str(d/"pre.txt")).returncode == 6
    assert r("getvar-diff", "--template").returncode == 64
    h = hashlib.sha256(b"abc").hexdigest()
    assert h in manifest(d)
    assert r("hash-check", str(d/"a.txt"), "3", h).returncode == 0
    assert r("hash-check", str(d/"a.txt"), "3", "0"*64).returncode == 5
print("PASS template-json(full/zero/duplicate/extra/missing/bad rc6) legacy redact manifest hash-check")
print(o)
