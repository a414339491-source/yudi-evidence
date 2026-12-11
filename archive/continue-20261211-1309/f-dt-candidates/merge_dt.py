#!/usr/bin/env python3
"""Read-only FDT parse + DT overlay semantic merge (own implementation, no libfdt).

Implements the subset of DT overlay semantics present in the stock DTBO entry:
 __fixups__ (external label -> base phandle), __local_fixups__ (overlay-internal
 phandle remap to a fresh range), fragment@N target/target-path + __overlay__
 recursive merge (property replace, child merge/create).
Explicitly NOT implemented / asserted absent: /delete-node/, /delete-property/,
 __symbols__ regeneration, memreserve merge from overlay (checked & reported),
 phandle collision beyond fresh-range remap, ABL/runtime fixups.
Inputs are read in place; nothing from the stock images is written out.
"""
import copy, hashlib, json, pathlib, re, struct, sys

HOME = pathlib.Path.home()
VB = HOME/"workspace/yudi-prep/stock-v14/vendor_boot.img"
DTBO = HOME/"workspace/yudi-prep/stock-v14/dtbo.img"
BASES = [  # per keyboard-main-20261211/se13-base-raw.txt, re-verified by hash below
 ("cape-v2/Cape LTE Only idx0", 21962752, 480788,
  "06e16991cf5029fd7cf05e34b47bbc7c88b4f61af24fa54f77a7550722afb767"),
 ("cape/Cape idx1", 22443540, 480776,
  "b6b6091d917bdd70ef626e071b477f3831721d236d4947aa57172084fa3d7c64"),
 ("capep/CapeP idx2", 22924316, 480824,
  "606df4bfebc6e354d4b01dd772d5fd5dfb7ffef1dc52d8d28fb04da481f162c8"),
]
ENTRY40 = (18224328, 657506,
 "999e7163c4c5900e6b15a3eeb434b47f897062edda2bb9e0e60fae5acd0e38ca")

def parse(d):
    u = lambda o: struct.unpack_from(">I", d, o)[0]
    assert u(0) == 0xd00dfeed
    total, so, sto, rsv, ver = u(4), u(8), u(12), u(16), u(20)
    ssz = u(36)
    reserves, i = [], rsv
    while True:
        a, s = struct.unpack_from(">QQ", d, i); i += 16
        if a == 0 and s == 0: break
        reserves.append((a, s))
    def cstr(o):
        e = d.index(b"\0", o); return d[o:e].decode()
    nodes, path, i, end = {}, [], so, so+ssz
    cur = None
    while i < end:
        tok = u(i); i += 4
        if tok == 1:
            name = cstr(i); i = (i+len(name)+1+3) & ~3
            path.append(name)
            cur = "/" + "/".join(p for p in path if p) if any(path) else "/"
            assert cur not in nodes, cur
            nodes[cur] = {}
        elif tok == 2:
            path.pop()
            cur = "/" + "/".join(p for p in path if p) if any(path) else "/"
        elif tok == 3:
            ln, no = u(i), u(i+4); i += 8
            nodes[cur][cstr(sto+no)] = bytes(d[i:i+ln]); i = (i+ln+3) & ~3
        elif tok == 4:
            pass
        elif tok == 9:
            break
        else:
            raise ValueError(f"bad token {tok}")
    return {"nodes": nodes, "reserves": reserves, "version": ver, "totalsize": total}

def strings(v):
    return [s.decode() for s in v.split(b"\0") if s]
def cells(v):
    return [struct.unpack_from(">I", v, j)[0] for j in range(0, len(v)//4*4, 4)]
def phandle_of(props):
    for k in ("phandle", "linux,phandle"):
        if k in props and len(props[k]) == 4: return cells(props[k])[0]
    return None

def merge(base, overlay):
    stats = {}
    nodes = copy.deepcopy(base["nodes"])
    ov = copy.deepcopy(overlay["nodes"])
    # absent-feature assertions (fail loud rather than silently mis-merge)
    for p, props in ov.items():
        assert "/delete-node/" not in p and "/delete-property/" not in props, p
    stats["overlay_memreserves"] = overlay["reserves"]
    symbols = {k: strings(v)[0] for k, v in nodes.get("/__symbols__", {}).items()}
    base_ph = {}
    for p, props in nodes.items():
        h = phandle_of(props)
        if h is not None: base_ph[p] = h
    # fresh phandle range for overlay-internal phandles
    fresh = max(base_ph.values(), default=0) + 1
    ov_ph = {}
    for p in sorted(ov):
        h = phandle_of(ov[p])
        if h is not None:
            assert h not in ov_ph, (h, p)
            ov_ph[h] = fresh; fresh += 1
            for k in ("phandle", "linux,phandle"):
                if k in ov[p]: ov[p][k] = struct.pack(">I", ov_ph[h])
    stats["overlay_phandles_remapped"] = len(ov_ph)
    def patch(path, prop, off, value):
        b = bytearray(ov[path][prop]); struct.pack_into(">I", b, off, value)
        ov[path][prop] = bytes(b)
    # __local_fixups__: mirror tree, property -> list of offsets
    nloc = 0
    for p, props in ov.items():
        if p == "/__local_fixups__" or p.startswith("/__local_fixups__/"):
            tgt = p[len("/__local_fixups__"):] or "/"
            for prop, v in props.items():
                for off in cells(v):
                    old = struct.unpack_from(">I", ov[tgt][prop], off)[0]
                    patch(tgt, prop, off, ov_ph[old]); nloc += 1
    stats["local_fixups_applied"] = nloc
    # __fixups__: label -> "path:property:offset" strings
    next_, missing = 0, []
    for label, v in ov.get("/__fixups__", {}).items():
        if label not in symbols or symbols[label] not in base_ph:
            missing.append(label); continue
        for ref in strings(v):
            path, prop, off = ref.rsplit(":", 2)
            patch(path, prop, int(off), base_ph[symbols[label]]); next_ += 1
    stats["external_fixups_applied"] = next_
    stats["external_fixup_labels_unresolved"] = missing
    # fragments in numeric order
    frags = sorted((p for p in ov if re.fullmatch(r"/fragment@\d+", p)),
                   key=lambda p: int(p.split("@")[1]))
    ph2path = {h: p for p, h in base_ph.items()}
    created = replaced = 0
    targets = []
    for f in frags:
        fp = ov[f]
        if "target-path" in fp:
            tgt = strings(fp["target-path"])[0]
        else:
            tgt = ph2path[cells(fp["target"])[0]]
        targets.append((f, tgt))
        src_root = f + "/__overlay__"
        assert src_root in ov, f
        for p in sorted(q for q in ov if q == src_root or q.startswith(src_root + "/")):
            rel = p[len(src_root):]
            dst = (tgt.rstrip("/") + rel) or "/"
            if dst not in nodes:
                nodes[dst] = {}; created += 1
            for k, v in ov[p].items():
                if k in nodes[dst] and nodes[dst][k] != v: replaced += 1
                nodes[dst][k] = v
    stats.update(fragments=len(frags), nodes_created=created,
                 props_replaced_with_different_value=replaced,
                 fragment_targets=targets)
    return nodes, stats

def show(v):
    if v is None: return "<absent>"
    if len(v) == 0: return "<present,empty>"
    if (v.endswith(b"\0") and 32 <= v[0] < 127 and b"\0\0" not in v
            and all(32 <= c < 127 or c == 0 for c in v)):
        return json.dumps(strings(v))
    if len(v) % 4 == 0:
        return "<" + " ".join(hex(c) for c in cells(v)) + ">"
    return f"<{len(v)}B sha256={hashlib.sha256(v).hexdigest()[:16]}>"

DISPLAY = re.compile(r"mdss|sde|dsi|display|splash|panel|msm_drm|backlight|disp_rdump|qcom,mdp", re.I)
UFS = re.compile(r"ufs", re.I)

def domain(p, props):
    if p == "/" or p in ("/memory", "/chosen") or p.startswith("/chosen/"):
        return "identity"
    if p == "/reserved-memory" or p.startswith("/reserved-memory/"):
        return "reserved"
    compat = " ".join(strings(props["compatible"])) if "compatible" in props else ""
    if UFS.search(p) or UFS.search(compat): return "ufs"
    if DISPLAY.search(p) or DISPLAY.search(compat): return "display"
    return None

def main():
    vb, dtbo = VB.read_bytes(), DTBO.read_bytes()
    print(f"vendor_boot {len(vb)} sha256={hashlib.sha256(vb).hexdigest()}")
    print(f"dtbo {len(dtbo)} sha256={hashlib.sha256(dtbo).hexdigest()}")
    off, size, h = ENTRY40
    raw = dtbo[off:off+size]
    assert hashlib.sha256(raw).hexdigest() == h
    overlay = parse(raw)
    print(f"entry40 off={off} size={size} sha256={h} nodes={len(overlay['nodes'])} "
          f"version={overlay['version']} totalsize={overlay['totalsize']} "
          f"memreserves={overlay['reserves']}")
    print("entry40 root:", {k: show(v) for k, v in sorted(overlay['nodes']['/'].items())})
    trees, bases = {}, {}
    for name, o, s, hh in BASES:
        raw = vb[o:o+s]; assert hashlib.sha256(raw).hexdigest() == hh, name
        b = parse(raw); bases[name] = b
        nodes, st = merge(b, overlay); trees[name] = nodes
        print(f"\n== {name} off={o} size={s} sha256={hh}")
        print(f"   base nodes={len(b['nodes'])} memreserves={b['reserves']} merged nodes={len(nodes)}")
        print("   merge stats:", {k: v for k, v in st.items() if k != 'fragment_targets'})
        print("   base root:", {k: show(v) for k, v in sorted(b['nodes']['/'].items())
                                 if k not in ('#address-cells','#size-cells')})
    names = list(trees)
    # phandle numbering comparability check (merged)
    maps = [{p: phandle_of(pr) for p, pr in t.items() if phandle_of(pr) is not None}
            for t in trees.values()]
    print("\nphandle maps identical across 3 merged trees:",
          maps[0] == maps[1] == maps[2], [len(m) for m in maps])
    allpaths = sorted(set().union(*(t.keys() for t in trees.values())))
    print("merged node path sets identical:",
          len({frozenset(t) for t in trees.values()}) == 1, "paths:", len(allpaths))
    diffs = []
    for p in allpaths:
        keys = sorted(set().union(*(t.get(p, {}).keys() for t in trees.values())))
        for k in keys:
            vals = [t.get(p, {}).get(k) for t in trees.values()]
            if not (vals[0] == vals[1] == vals[2]):
                diffs.append((p, k, vals))
    print(f"\nTOTAL differing (path,property) across 3 merged trees: {len(diffs)}")
    for p, k, vals in diffs:
        d = domain(p, trees[names[0]].get(p, {}))
        print(f"DIFF domain={d} {p} :: {k}")
        for n, v in zip(names, vals): print(f"    {n}: {show(v)}")
    # domain inventories (from idx1 merged; equality proven above where no DIFF)
    ref = trees[names[1]]
    for dom in ("identity", "reserved", "display", "ufs"):
        ps = [p for p in sorted(ref) if domain(p, ref[p]) == dom]
        print(f"\n== domain {dom}: {len(ps)} nodes")
        for p in ps: print("  ", p)
    print("\n-- identity detail (merged idx1) --")
    for p in ("/", "/memory", "/chosen"):
        print(p, {k: show(v) for k, v in sorted(ref.get(p, {}).items())})
    print("\n-- reserved-memory detail (merged idx1) --")
    for p in sorted(ref):
        if p.startswith("/reserved-memory/"):
            pr = ref[p]
            print(p, {k: show(pr[k]) for k in sorted(pr)
                      if k in ("reg","no-map","status","compatible","size","alignment",
                               "alloc-ranges","label","reusable","phandle")})
    print("\n-- UFS detail (merged idx1) --")
    for p in sorted(ref):
        if domain(p, ref[p]) == "ufs":
            print(p, {k: show(v) for k, v in sorted(ref[p].items())})
    print("\n-- display key detail (merged idx1: status/compatible/reg only) --")
    for p in sorted(ref):
        if domain(p, ref[p]) == "display":
            pr = ref[p]
            print(p, {k: show(pr[k]) for k in ("compatible","reg","status","label",
                      "qcom,mdss-dsi-panel-name","qcom,mdss-dsi-panel-type",
                      "qcom,mdss-dsi-bpp") if k in pr})
    # overlay effect within domains: base idx1 vs merged idx1 (count + reserved/identity list)
    b = bases[names[1]]["nodes"]
    for dom in ("identity","reserved","display","ufs"):
        ch = []
        for p in sorted(set(b) | set(ref)):
            if domain(p, ref.get(p, b.get(p, {}))) != dom: continue
            for k in sorted(set(b.get(p, {})) | set(ref.get(p, {}))):
                if b.get(p, {}).get(k) != ref.get(p, {}).get(k): ch.append((p, k))
        print(f"\noverlay effect {dom}: {len(ch)} (path,property) changed/added vs cape base")
        if dom in ("identity", "reserved", "ufs"):
            for p, k in ch:
                print(f"   {p} :: {k}: {show(b.get(p,{}).get(k))} -> {show(ref.get(p,{}).get(k))}")

if __name__ == "__main__":
    main()
