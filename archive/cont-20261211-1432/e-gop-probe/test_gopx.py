#!/usr/bin/env python3
"""Synthetic GOPX tests only: mutated QEMU log shell, 8x8-class invented GOP
values, recomputed FNV. No device, no yudi values, not hardware evidence."""
import hashlib, importlib.util, re, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).parent; ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("pp", HERE/"probe_parser_v22_draft.py")
pp = importlib.util.module_from_spec(spec); spec.loader.exec_module(pp)
raw = (ROOT/"adt-probe-batch2-20261211/tests/qemu-serial-v21.log").read_text(errors="replace")
sec = raw[raw.index("[probe-v2/start]"):raw.index("[probe-v2/end]")+14].splitlines()
PAGE = "-- page: press any key (auto in 10s) --"
B22 = "[probe-v2/start] yudi read-only probe v2.2-gopx-draft UNAPPROVED (offline draft)"
NF, INV, DEV = "800000000000000e", "8000000000000002", "8000000000000007"

def make(lines, banner=B22):
    out, done = [], False
    for l in sec:
        if l.startswith("[probe-v2/start]"): out.append(banner); continue
        if l.startswith("GOP "):
            if not done: out += lines; done = True
            continue
        if l.startswith("[probe-v2/check]") or l == "[probe-v2/end]": continue
        out.append(l)
    counted = [l for l in out if l != PAGE]
    out += [f"[probe-v2/check] lines_before={len(counted)} fnv1a32=0x{pp.fnv1a32(counted):x}", "[probe-v2/end]"]
    return "\n".join(out) + "\n"
def parse(lines, banner=B22): return pp.Parser(make(lines, banner), {}).parse()
def H(status="0", count=1, ok=1, fail=0, ch=0):
    return f"GOPX handles status=0x{status} count={count} protocol_ok={ok} protocol_fail={fail} console_handle_idx={ch}"
def C(status="0", handle="present", gop="present", mode="present", info="present", idx=0, m=1):
    return f"GOPX console status=0x{status} handle={handle} gop={gop} mode={mode} info={info} instance_idx={idx} instance_matches={m}"
def L(status="0", gop="present", mode="present", info="present", idx=0, m=1):
    return f"GOPX locate status=0x{status} gop={gop} mode={mode} info={info} instance_idx={idx} instance_matches={m}"
def M(r, mode=0, maxm=1, soi=36, base="80000000", n=256):
    return f"GOPX {r} mode mode={mode} max_mode={maxm} sizeofinfo={soi} fb_base=0x{base} fb_bytes={n}"
def I(r, ver=0, w=8, h=8, s=8, f=1, masks="0x0,0x0,0x0,0x0"):
    return f"GOPX {r} info version={ver} {w}x{h} stride_px={s} format={f} masks={masks}"
def same(**kw):
    mk = {k: kw[k] for k in ("mode","maxm","soi","base","n") if k in kw}
    ik = {k: kw[k] for k in ("ver","w","h","s","f","masks") if k in kw}
    d = []
    for r in ("console","locate"):
        d.append(M(r, **mk))
        d.append(f"GOPX {r} info withheld sizeofinfo<36" if mk.get("soi",36) < 36 else I(r, **ik))
    return [H(), C(), L(), "GOPX identity same_instance=yes"] + d

fails = []; total = 0
def check(name, ok, extra=""):
    global total; total += 1
    print(("PASS" if ok else "FAIL"), name, extra)
    if not ok: fails.append(name)
def gate(d): return d["gopx"].get("darwinboot_derived", {}) if isinstance(d["gopx"], dict) else {}
def case(name, lines, valid, boot=None, route=None, banner=B22):
    d = parse(lines, banner); ok = d["valid"] == valid
    if boot: ok = ok and gate(d).get("bootvideo") == boot
    if route: ok = ok and gate(d).get("selected_route") == route
    check(name, ok, f"valid={d['valid']} gate={gate(d)} errors={d['errors'][:2]}")
    return d

d = case("same-bgr-ok", same(), True, "FIELDS-OK", "console")
check("schema2+compat+e6", d["schema"].endswith("/2-draft") and d["gop"]["size_of_info"] == 36
      and d["e6_runtime_contract_v1"]["framebuffer"] == [0x80000000, 256])
case("multi-console-selected-locate-bad", [H(count=2, ok=2), C(idx=1), L(idx=0),
     "GOPX identity same_instance=no", M("console"), I("console"),
     M("locate", base="0", n=0), I("locate", f=3)], True, "FIELDS-OK", "console")
case("console-err-locate-ok", [H(ch=-1), C(INV, gop="null", mode="na", info="na", idx=-1, m=0), L(),
     "GOPX identity same_instance=unknown", M("locate"), I("locate")], True, "FIELDS-OK", "locate")
d = case("true-not-found", [H(NF, 0, 0, 0, -1), C(INV, handle="null", gop="null", mode="na", info="na", idx=-1, m=0),
     L(NF, gop="null", mode="na", info="na", idx=-1, m=0), "GOPX identity same_instance=unknown"],
     True, "NO-GOP-VIDEO-ZERO", "none")
check("not-found-reason", d["gop"]["present"] is False and "NOT_FOUND" in d["gop"]["reason"])
case("other-error-fail", [H(DEV, 0, 0, 0, -1), C(INV, gop="null", mode="na", info="na", idx=-1, m=0),
     L(DEV, gop="present-on-error", mode="na", info="na", idx=-1, m=0),
     "GOPX identity same_instance=unknown"], True, "FAIL-STATUS", "none")
case("sizeofinfo35-withheld", same(soi=35), True, "COMPROMISED-DATA", "console")
case("mode-null", [H(), C(mode="null", info="na"), L(mode="null", info="na"),
     "GOPX identity same_instance=yes"], True, "COMPROMISED-DATA", "console")
case("info-null", [H(), C(info="null"), L(info="null"), "GOPX identity same_instance=yes",
     M("console"), M("locate")], True, "COMPROMISED-DATA", "console")
case("gop-null-success", [H(ok=0, fail=1), C(gop="null", mode="na", info="na", idx=-1, m=0),
     L(NF, gop="null", mode="na", info="na", idx=-1, m=0), "GOPX identity same_instance=unknown"],
     True, "FAIL-GOP-NULL-DEREF-RISK", "console")
d = case("bitmask2-masks-kept", same(f=2, masks="0xff0000,0xff00,0xff,0xff000000"), True, "UNSUPPORTED-FORMAT")
check("masks-raw", d["gopx"]["console"]["info"]["masks_rgb_reserved"] == [0xff0000, 0xff00, 0xff, 0xff000000])
case("bltonly3", same(f=3, base="0", n=0), True, "UNSUPPORTED-FORMAT")
d = case("mode-ge-max-anomaly-not-error", same(mode=1, maxm=1), True, "FIELDS-OK")
check("maxmode-count-anomaly", any("is a count" in a for a in d["gopx"]["anomalies"]))
d = case("version9-anomaly", same(ver=9), True, "FIELDS-OK")
check("version-anomaly", any("version=9" in a for a in d["gopx"]["anomalies"]))
case("nonzero-nonerror", [H(), C("1", gop="present-on-error", mode="na", info="na", idx=-1, m=0), L(),
     "GOPX identity same_instance=unknown", M("locate"), I("locate")], True, "UNKNOWN-NONZERO-NONERROR", "console")
d = case("d1-too-large", same(w=16385, s=16385, n=524320), True, "FIELDS-OK")
check("d1-stop-large", gate(d)["d1_geometry"] == "STOP-too-large")
d = case("fb-short", same(n=255), True, "COMPROMISED-DATA")
check("e6-fb-withheld-on-bad-gate", d["e6_runtime_contract_v1"]["framebuffer"] == "missing")
case("handles-fail-console-ok", [H(DEV, 0, 0, 0, -1), C(idx=-1, m=0),
     L(INV, gop="null", mode="na", info="na", idx=-1, m=0), "GOPX identity same_instance=unknown",
     M("console"), I("console")], True, "FIELDS-OK", "console")
case("stride-pad-fb-larger", same(s=16, n=9999), True, "FIELDS-OK")
# structural invalid
case("gopx-in-v21", same(), False, banner="[probe-v2/start] yudi read-only probe v2.1 (offline draft)")
case("legacy-in-v22", same() + ["GOP absent"], False)
case("missing-identity", [l for l in same() if "identity" not in l], False)
bad = same(); bad[-1] = I("locate", w=9, s=9); case("same-yes-fields-differ", bad, False)
bad = same(soi=35); bad[5] = I("console"); case("info-despite-short-sizeofinfo", bad, False)
bad = same(); bad[5] = "GOPX console info withheld sizeofinfo<36"; case("withheld-despite-36", bad, False)
bad = same(); bad[0] = H(count=2, ok=1, fail=0); case("ok-fail-ne-count", bad, False)
case("duplicate-mode", same() + [M("console")], False)
bad = same(); bad[4] = M("console", base="8000000A"); case("uppercase-hex", bad, False)
case("untrusted-mode-line", [H(), C(INV, gop="null", mode="na", info="na", idx=-1, m=0), L(),
     "GOPX identity same_instance=unknown", M("console"), M("locate"), I("locate")], False)
bad = same(); bad[1] = C(idx=5); case("idx-out-of-bounds", bad, False)
case("mask-u32-overflow", same(masks="0x100000000,0x0,0x0,0x0"), False)
case("querymode-line-unknown", same() + ["GOPX console querymode 0 8x8"], False)
case("same-unknown-when-both", [l.replace("same_instance=yes", "same_instance=unknown") for l in same()], False)
# v2.1 regression + source/compile checks
d = pp.Parser(raw, {}).parse()
check("v21-qemu-regression", d["valid"] and d["schema"] == "yudi-probe-v2-parsed/1" and d["gopx"] == "missing", str(d["errors"][:2]))
src = (HERE/"yudi-probe-v22-gopx-draft.c").read_text()
blk = src.split("#if YUDI_GOPX_UNAPPROVED\n/* GOPX:")[1].split("\n#endif\n")[0]
check("default-off", "#define YUDI_GOPX_UNAPPROVED 0" in src)
check("no-state-calls-in-gopx", not re.search(r"(QueryMode|SetMode|Blt|EDID|ExitBootServices)\s*\(", blk)
      and not re.search(r"\*\s*\(?[^)]*FrameBufferBase|FrameBufferBase\s*\[", blk))
check("sizeofinfo-gate-before-info", blk.index("SizeOfInfo<sizeof(GOP_INFO)") < blk.index("GOP_INFO *i=m->Info"))
check("emit7-regex7", len(re.findall(r'emitf\("GOPX ', src)) == 7 and sum(k.startswith("gopx_") for k in pp.P) == 7)
check("inuse-untouched",
      hashlib.sha256((ROOT/"adt-probe-batch2-20261211/yudi-probe-v21.c").read_bytes()).hexdigest().startswith("de86d2bb")
      and hashlib.sha256((ROOT/"adt-probe-batch2-20261211/probe_parser_v21.py").read_bytes()).hexdigest().startswith("ad258302"))
with tempfile.TemporaryDirectory() as t:
    outs = []
    for name, extra in (("default", []), ("on", ["-DYUDI_GOPX_UNAPPROVED=1"])):
        o = f"{t}/{name}.o"
        r = subprocess.run(["gcc","-std=gnu11","-Wall","-Wextra","-ffreestanding","-fno-stack-protector",
                            *extra, "-c", str(HERE/"yudi-probe-v22-gopx-draft.c"), "-o", o],
                           capture_output=True, text=True)
        outs.append((r.returncode, b"GOPX" in Path(o).read_bytes() if r.returncode == 0 else None,
                     r.stderr.count("warning:")))
    check("compile-default-no-gopx/on-gopx", outs[0][:2] == (0, False) and outs[1][:2] == (0, True), str(outs))
print(f"{total-len(fails)}/{total} PASS first_error={fails[0] if fails else 'none'}")
sys.exit(1 if fails else 0)
