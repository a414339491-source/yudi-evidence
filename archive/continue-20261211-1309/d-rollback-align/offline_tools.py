#!/usr/bin/env python3
"""Offline unlock-day helpers. No device, network, subprocess, or write-to-device code.

  offline_tools.py getvar-diff [--template partition-template.json] PRE.txt [POST.txt]
                                                    # redacted diff; never prints ID lines
  offline_tools.py manifest DIR                     # relative path | bytes | sha256
  offline_tools.py hash-check FILE BYTES SHA256     # streaming, exit 0 only on exact match
Getvar field set on the real unit is unverified: unknown non-sensitive keys are
kept verbatim, missing keys are reported missing, nothing is defaulted.
"""
import collections, hashlib, json, re, sys
from pathlib import Path

SENS = re.compile(r"serial|imei|meid|\bmac\b|cmdline|androidboot\.|bootargs|"
                  r"uuid|ecid|cpuid|token|secret|password", re.I)
LINE = re.compile(r"^\s*(?:\(bootloader\)\s*)?([A-Za-z0-9_.:\-]+)\s*:\s*(.*?)\s*$")
# Legacy fallback only when --template is not given: factory-template sizes
# documented in unlock-prereq-20261211.txt sec.2.5. Template is NOT the unit;
# userdata template size=0, hence deliberately absent. Prefer --template
# partition-template.json (full factory template; differences recorded only).
TEMPLATE = {"persist": 67108864, "persistbak": 67108864, "super": 11811160064}

def load_template_json(text):
    """Validate a partition-template.json; raise ValueError on any mismatch."""
    d = json.loads(text)
    parts = d.get("partitions")
    if not isinstance(parts, list) or not parts:
        raise ValueError("template partitions missing/empty")
    if "entry_count" in d and d["entry_count"] != len(parts):
        raise ValueError("template entry_count mismatch")
    by = collections.defaultdict(list)
    for e in parts:
        if not isinstance(e.get("label"), str) or not e["label"] \
                or not isinstance(e.get("template_bytes"), int) or e["template_bytes"] < 0 \
                or not isinstance(e.get("lun"), int):
            raise ValueError(f"bad template entry {e!r}")
        by[e["label"]].append(e)
    if "unique_labels" in d and d["unique_labels"] != len(by):
        raise ValueError("template unique_labels mismatch")
    return {"entries": parts, "by_label": dict(by)}

def _template_cmp(name, n, template):
    if template is None:
        t = TEMPLATE.get(name)
        return ("template=not-documented-locally" if t is None else
                f"template={t} {'SAME' if n==t else 'DIFFERENT(record only, not a fault)'}")
    es = template["by_label"].get(name)
    if not es:
        return "template=not-in-template(record only, not a fault)"
    if len(es) > 1:
        return (f"template=DUPLICATE_LABEL entries={len(es)} "
                f"LUNs={[e['lun'] for e in es]} sizes={[e['template_bytes'] for e in es]} "
                "NOT_COMPARED(label alone is ambiguous)")
    e = es[0]
    if e["template_bytes"] == 0:
        return f"template=0 LUN{e['lun']} NOT_COMPARED(zero/grow-to-fill template, not a fault)"
    return (f"template={e['template_bytes']} LUN{e['lun']} "
            f"{'SAME' if n==e['template_bytes'] else 'DIFFERENT(record only, not a fault)'}")

def parse_getvar(text):
    out, dropped, dup = {}, 0, []
    for ln in text.splitlines():
        if SENS.search(ln):
            dropped += 1; continue
        m = LINE.match(ln)
        if not m: continue
        k, v = m.groups()
        if k in out and out[k] != v: dup.append(k)
        out[k] = v
    return out, dropped, sorted(set(dup))

def num(v):
    try: return int(v, 16) if v.lower().startswith("0x") else int(v)
    except (ValueError, AttributeError): return None

def getvar_diff(pre, post=None, template=None):
    a, da, dupa = parse_getvar(pre)
    lines = [f"pre keys={len(a)} sensitive_lines_dropped={da} conflicting_duplicates={dupa or 'none'}",
             "human line-by-line review of the controlled original still required"]
    for k in ("product","anti","unlocked","current-slot","is-userspace",
              "max-download-size","version-bootloader"):
        lines.append(f"pre {k}={a.get(k,'MISSING')}")
    sizes = {k.split(":",1)[1]: v for k,v in a.items() if k.startswith("partition-size:")}
    types = {k.split(":",1)[1]: v for k,v in a.items() if k.startswith("partition-type:")}
    lines.append(f"partition-size keys={len(sizes)} partition-type keys={len(types)}")
    if template is not None:
        lines.append(f"factory template entries={len(template['entries'])} "
                     f"unique_labels={len(template['by_label'])} (NOT the unit; record only)")
    for name in sorted(sizes):
        n = num(sizes[name]); cmp_ = _template_cmp(name, n, template)
        lines.append(f"part {name} size_raw={sizes[name]} bytes={n if n is not None else 'UNPARSED'} "
                     f"type={types.get(name,'MISSING')} {cmp_}")
    if "userdata" not in sizes:
        lines.append("part userdata MISSING from getvar (geometry still unknown; do not guess)")
    if template is not None:
        missing = sorted(set(template["by_label"]) - set(sizes))
        lines.append(f"template labels absent from getvar partition-size "
                     f"({len(missing)}/{len(template['by_label'])}, record only; "
                     f"getvar field set unverified): {missing}")
        extra = sorted(set(sizes) - set(template["by_label"]))
        lines.append(f"getvar partition-size labels not in template ({len(extra)}): {extra}")
    if post is not None:
        b, db, dupb = parse_getvar(post)
        lines.append(f"post keys={len(b)} sensitive_lines_dropped={db} conflicting_duplicates={dupb or 'none'}")
        for k in sorted(set(a)|set(b)):
            if a.get(k) != b.get(k):
                lines.append(f"DIFF {k}: pre={a.get(k,'MISSING')} post={b.get(k,'MISSING')}")
        lines.append("diff is a record only: any unexpected change = stop and report, no auto-fix")
    return "\n".join(lines)+"\n"

def sha256_file(p):
    h = hashlib.sha256()
    with open(p,"rb") as f:
        for c in iter(lambda: f.read(1<<20), b""): h.update(c)
    return h.hexdigest()

def manifest(root):
    root = Path(root); rows=[]
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rows.append(f"{p.relative_to(root)} | {p.stat().st_size} B | SHA-256 {sha256_file(p)}")
    return "\n".join(rows)+("\n" if rows else "EMPTY\n")

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1]==["getvar-diff"] and len(a) >= 2:
        rest, template = a[1:], None
        if rest[:1] == ["--template"]:
            if len(rest) < 3: print(__doc__); sys.exit(64)
            try:
                template = load_template_json(Path(rest[1]).read_text())
            except Exception as e:
                print(f"STOP bad template: {e}"); sys.exit(6)
            rest = rest[2:]
        if len(rest) not in (1, 2): print(__doc__); sys.exit(64)
        print(getvar_diff(Path(rest[0]).read_text(errors="replace"),
              Path(rest[1]).read_text(errors="replace") if len(rest)==2 else None,
              template=template), end="")
    elif a[:1]==["manifest"] and len(a)==2:
        print(manifest(a[1]), end="")
    elif a[:1]==["hash-check"] and len(a)==4:
        p=Path(a[1])
        if not re.fullmatch(r"[0-9a-f]{64}", a[3]): print("STOP sha256 must be 64 lowercase hex"); sys.exit(2)
        if not p.is_file(): print("STOP missing file"); sys.exit(3)
        n, h = p.stat().st_size, sha256_file(p)
        print(f"bytes={n} expected={a[2]} sha256={h}")
        if n != int(a[2]): print("STOP byte count mismatch"); sys.exit(4)
        if h != a[3]: print("STOP sha256 mismatch (do not repair, do not substitute source)"); sys.exit(5)
        print("PASS exact bytes+sha256")
    else:
        print(__doc__); sys.exit(64)
