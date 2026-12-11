#!/usr/bin/env python3
"""Offline GOP consumer-gate vs probe-v2.1 parser reconciliation.
Synthetic logs only (mutated QEMU log, checksums recomputed); no device,
no guessed yudi values: synthetic geometry is 8x8 unless testing a bound.
Gate mirrors BootVideo.h + NativeLegacyDisplay startHardware geometry;
fields the probe never emits (SizeOfInfo, selection) stay UNKNOWN."""
import importlib.util, re, sys
from pathlib import Path
ROOT=Path.home()/"workspace/yudi-prep"
spec=importlib.util.spec_from_file_location("pp",ROOT/"adt-probe-batch2-20261211/probe_parser_v21.py")
pp=importlib.util.module_from_spec(spec); spec.loader.exec_module(pp)
raw=(ROOT/"adt-probe-batch2-20261211/tests/qemu-serial-v21.log").read_text(errors="replace")
sec=raw[raw.index("[probe-v2/start]"):raw.index("[probe-v2/end]")+len("[probe-v2/end]")].splitlines()
PAGE="-- page: press any key (auto in 10s) --"
def make(gop_lines):
    out=[]
    for l in sec:
        if l.startswith("GOP "):
            if gop_lines is not None: out+=gop_lines; gop_lines=None
            continue
        if l.startswith("[probe-v2/check]"): continue
        if l=="[probe-v2/end]": continue
        out.append(l)
    counted=[l for l in out if l!=PAGE]
    out.append(f"[probe-v2/check] lines_before={len(counted)} fnv1a32=0x{pp.fnv1a32(counted):x}")
    out.append("[probe-v2/end]"); return "\n".join(out)+"\n"
def parse(lines): return pp.Parser(make(lines),{}).parse()
def gate(g):
    """Returns (bootvideo, d1_geometry, unknowns). UNKNOWN never passes."""
    if not isinstance(g,dict) or not g.get("present"): return ("ABSENT-OR-UNKNOWN","STOP",["status","selection"])
    if not {"width","height","stride_px","format"} <= set(g): return ("INCOMPLETE","STOP",["SizeOfInfo","selection"])
    w,h,s,f,b,n=g["width"],g["height"],g["stride_px"],g["format"],g.get("fb_base",0),g.get("fb_bytes",0)
    if f!=1: return ("UNSUPPORTED","STOP",["SizeOfInfo","selection"])  # 1=BGR; 0 RGB 2 BitMask 3 BltOnly
    row=s*4
    if not w or not h or s<w or h>(2**64-1)//max(row,1): return ("COMPROMISED","STOP",["SizeOfInfo","selection"])
    need=row*h
    if not b or b&3 or n<need or b>(2**64-1)-n: return ("COMPROMISED","STOP",["SizeOfInfo","selection"])
    d1="OK" if w<=16384 and h<=16384 else "STOP-too-large"  # depth32/rotate0/display1 are loader-derived, not probe fields
    return ("FIELDS-OK",d1,["SizeOfInfo","selection"])
cases=[
 ("bgr-ok",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0x80000000 fb_bytes=256"],True,("FIELDS-OK","OK")),
 ("stride-pad-fb-larger",["GOP 8x8 stride_px=16 format=1","GOP fb_base=0x80000000 fb_bytes=9999"],True,("FIELDS-OK","OK")),
 ("rgb0",["GOP 8x8 stride_px=8 format=0","GOP fb_base=0x80000000 fb_bytes=256"],True,("UNSUPPORTED","STOP")),
 ("bitmask2-no-masks",["GOP 8x8 stride_px=8 format=2","GOP fb_base=0x80000000 fb_bytes=256"],True,("UNSUPPORTED","STOP")),
 ("bltonly3",["GOP 8x8 stride_px=8 format=3 BltOnly","GOP fb_base=0x0 fb_bytes=0"],True,("UNSUPPORTED","STOP")),
 ("format99-parser-accepts",["GOP 8x8 stride_px=8 format=99","GOP fb_base=0x80000000 fb_bytes=256"],True,("UNSUPPORTED","STOP")),
 ("zero-width",["GOP 0x8 stride_px=8 format=1","GOP fb_base=0x80000000 fb_bytes=256"],True,("COMPROMISED","STOP")),
 ("stride-short",["GOP 8x8 stride_px=7 format=1","GOP fb_base=0x80000000 fb_bytes=256"],True,("COMPROMISED","STOP")),
 ("fb-zero",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0x0 fb_bytes=256"],True,("COMPROMISED","STOP")),
 ("fb-unaligned2",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0x80000002 fb_bytes=256"],True,("COMPROMISED","STOP")),
 ("fb-short",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0x80000000 fb_bytes=255"],True,("COMPROMISED","STOP")),
 ("fb-overflow",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0xfffffffffffffffc fb_bytes=256"],True,("COMPROMISED","STOP")),
 ("d1-too-large",["GOP 16385x8 stride_px=16385 format=1","GOP fb_base=0x80000000 fb_bytes=524320"],True,("FIELDS-OK","STOP-too-large")),
 ("absent-conflated",["GOP absent"],True,("ABSENT-OR-UNKNOWN","STOP")),
 ("blt-marker-lie",["GOP 8x8 stride_px=8 format=1 BltOnly","GOP fb_base=0x80000000 fb_bytes=256"],False,None),
 ("missing-fb-line",["GOP 8x8 stride_px=8 format=1"],False,None),
 ("duplicate-gop",["GOP 8x8 stride_px=8 format=1","GOP 8x8 stride_px=8 format=1","GOP fb_base=0x80000000 fb_bytes=256"],False,None),
 ("fb-before-mode",["GOP fb_base=0x80000000 fb_bytes=256"],False,None),
 ("unknown-sizeofinfo-line",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0x80000000 fb_bytes=256","GOP sizeofinfo=36"],False,None),
 ("uppercase-hex",["GOP 8x8 stride_px=8 format=1","GOP fb_base=0x8000000A fb_bytes=256"],False,None),
]
fails=[]
for name,lines,valid,want in cases:
    d=parse(lines); ok=d["valid"]==valid
    if want: ok=ok and gate(d["gop"])[:2]==want and bool(gate(d["gop"])[2])
    print(("PASS" if ok else "FAIL"),name,"parser_valid=",d["valid"],"gate=",gate(d["gop"]) if isinstance(d["gop"],dict) else d["gop"],"errors=",d["errors"][:2])
    if not ok: fails.append(name)
# source reconciliation: probe emits exactly 3 GOP line shapes; parser has exactly 3 GOP regexes
src=(ROOT/"adt-probe-batch2-20261211/yudi-probe-v21.c").read_text()
checks=[
 ("probe-3-gop-emitf",len(re.findall(r'emitf\("GOP ',src))==3),
 ("parser-3-gop-regex",sum(k.startswith("gop") for k in pp.P)==3),
 ("probe-locate-only","LocateProtocol(&g_gop" in src and "ConsoleOutHandle,0" not in src and "HandleProtocol(st->ConsoleOutHandle" not in src),
 ("probe-no-sizeofinfo-emit",not re.search(r'emitf\("[^"]*SizeOfInfo|emitf\("[^"]*sizeofinfo',src)),
 ("probe-no-masks-mode-edid",all(x not in src.split("/* GOP (v1 item) */")[1].split("/* config tables")[0] for x in ("Masks","MaxMode","SizeOfInfo","QueryMode","EDID","backlight"))),
 ("probe-hex-lowercase",'c==\'X\') o=put_u(o,end,va_arg(ap,uint64_t),16,0)' in src),
]
for n,ok in checks:
    print(("PASS" if ok else "FAIL"),n)
    if not ok: fails.append(n)
# fields.tsv integrity
rows=[l.split("\t") for l in (Path(__file__).parent/"fields.tsv").read_text().splitlines()[1:] if l]
ok=len(rows)==29 and all(len(r)==6 and all(r) for r in rows) and len({r[0] for r in rows})==29
print(("PASS" if ok else "FAIL"),f"fields.tsv rows={len(rows)} unique={len({r[0] for r in rows})}")
if not ok: fails.append("fields")
print(f"{len(cases)+len(checks)+1-len(fails)}/{len(cases)+len(checks)+1} PASS first_error={fails[0] if fails else 'none'}")
sys.exit(1 if fails else 0)
