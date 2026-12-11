#!/usr/bin/env python3
"""C: probe v2.1 end-to-end reconciliation + negatives. Offline only, no device.
Fresh QEMU log (c-qemu-serial.log) + fresh host compile log (c-host-fdt.txt)
-> probe_parser_v21.py CLI -> independent recount/FNV/field cross-checks.
Negatives include FNV-RECOMPUTED forgeries (so refusal must come from cross-checks,
not just stale checksum), plus explicit limitation demos where a self-consistent
forgery is NOT detectable by the parser (FNV = transcription check, not auth)."""
import json, re, subprocess, sys
from pathlib import Path
O = Path(__file__).parent; Y = O.parent
S = Y/"adt-probe-batch2-20261211"; PARSER = S/"probe_parser_v21.py"
PAGE = "-- page: press any key (auto in 10s) --"
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
results = []
def ck(cond, name, extra=""):
    results.append((bool(cond), name, extra))
    print(("ok   " if cond else "FAIL ") + name + (f"  {extra}" if extra else ""))

def fnv(lines):  # independent reimplementation
    h = 0x811c9dc5
    for l in lines:
        for b in (l+"\n").encode(): h = ((h ^ b) * 0x01000193) & 0xffffffff
    return h
def section(text):
    raw = [ANSI.sub("", l).rstrip("\r") for l in text.split("\n")]
    s = next(i for i,l in enumerate(raw) if l.startswith("[probe-v2/start]"))
    e = next(i for i in range(s,len(raw)) if raw[i]=="[probe-v2/end]")
    return raw[s:e+1]
def recheck(lines):
    """Rebuild a correct check line (attacker-grade forgery: FNV+count fixed)."""
    body = [l for l in lines if not l.startswith("[probe-v2/check]") and l != "[probe-v2/end]"]
    counted = [l for l in body if l != PAGE]
    return body + [f"[probe-v2/check] lines_before={len(counted)} fnv1a32=0x{fnv(counted):x}",
                   "[probe-v2/end]"]
def run_cli(path, tag, env="QEMU AAVMF simulation"):
    j = O/f"c-{tag}.json"
    r = subprocess.run([sys.executable, str(PARSER), str(path), "--json", str(j),
                        "--collection-environment", env], capture_output=True, text=True)
    return r, (json.loads(j.read_text()) if j.exists() else {})

qtext = (O/"c-qemu-serial.log").read_text(errors="replace")
htext = (O/"c-host-fdt.txt").read_text()
qsec, hsec = section(qtext), section(htext)
(O/"c-qemu-section.txt").write_text("\n".join(qsec)+"\n")

# ---- positives: CLI ----
r, q = run_cli(O/"c-qemu-serial.log", "qemu")
ck(r.returncode==0 and q.get("valid") is True, "P1 fresh QEMU CLI rc=0 valid", f"rc={r.returncode} errors={q.get('errors')}")
r, h = run_cli(O/"c-host-fdt.txt", "host", "host reference DTB, not device")
ck(r.returncode==0 and h.get("valid") is True, "P2 fresh host CLI rc=0 valid", f"rc={r.returncode} errors={h.get('errors')}")

for tag, sec, d in [("QEMU",qsec,q),("host",hsec,h)]:
    counted=[l for l in sec[:-2] if l!=PAGE]
    m=re.match(r"\[probe-v2/check\] lines_before=(\d+) fnv1a32=0x([0-9a-f]+)$", sec[-2])
    ck(m and int(m[1])==len(counted) and int(m[2],16)==fnv(counted)
       and d["check"]["computed_fnv1a32"]==fnv(counted),
       f"P3/P4 {tag} independent lines+FNV", f"section={len(sec)} lines_before={len(counted)} fnv=0x{fnv(counted):x} page={sum(l==PAGE for l in sec)}")

old = section((S/"tests/qemu-serial-v21.log").read_text(errors="replace"))
diff=[(a,b) for a,b in zip(qsec,old) if a!=b]
ck(len(qsec)==len(old) and len(diff)==2 and diff[0][0].startswith("CPU CNTVCT")
   and diff[1][0].startswith("[probe-v2/check]"),
   "P5 fresh QEMU vs in-record: only CNTVCT+check differ", f"diff_lines={len(diff)} fresh={diff[0][0] if diff else ''}")

# independent field reconciliation (raw lines, not parser's word)
img=re.search(r"IMAGE base=0x([0-9a-f]+) size=(\d+) code_type=(\d+) data_type=(\d+)", "\n".join(qsec))
maps=[(int(a),int(b,16),int(c)) for a,b,c in re.findall(r"^M type=(\d+) start=0x([0-9a-f]+) pages=(\d+)", "\n".join(qsec), re.M)]
t1=[x for x in maps if x[0]==1]
ck(img and len(t1)==1 and t1[0][1]==int(img[1],16) and t1[0][2]*4096==int(img[2]),
   "P6 IMAGE == sole map type1 (LoaderCode) base & pages*4096=size",
   f"base=0x{int(img[1],16):x} size={img[2]} pages={t1[0][2]}")
me=re.search(r"\[map/end\] entries=(\d+) conventional_pages=(\d+) largest_conventional_pages=(\d+)", "\n".join(qsec))
conv=[p for t,_,p in maps if t==7]
ck((len(maps),sum(conv),max(conv))==tuple(map(int,me.groups())),
   "P7 map entries/conv/largest recount", f"{len(maps)}/{sum(conv)}/{max(conv)}")
geo=[tuple(map(int,x)) for x in re.findall(r"^B \d+ block=(\d+) last=(\d+) bytes=(\d+)", "\n".join(qsec), re.M)]
ck(len(geo)==2 and all((l+1)*b==by for b,l,by in geo), "P8 BlockIO bytes=(last+1)*block", str(geo))
ct=re.search(r"CNTVCT t0=(\d+) t1=(\d+) delta_100ms=(\d+)", "\n".join(qsec))
t0,t1v,dl=map(int,ct.groups()); ck(t1v-t0==dl, "P9 CNTVCT delta", f"{dl} vs CNTFRQ/10=6250000")
ck({k:q["image"][k] for k in ("base","size","code_type","data_type")}=={"base":int(img[1],16),"size":int(img[2]),"code_type":1,"data_type":2}
   and q["probe_version"]=="2.1" and q["fdt_summaries"][0]["present"] is False,
   "P10 parser JSON IMAGE/version/FDT-absent", str(q["image"]))

H="\n".join(hsec)
ext=re.search(r"FDT ext rsv_nodes=(\d+) rsv_regs=(\d+) memrsv=(\d+) cpu_regs=(\d+) initrd=(\w+)", H)
recount=(len(re.findall(r"^FDT rsv-node ",H,re.M)), len(re.findall(r"^FDT rsv \d+ reg ",H,re.M)),
         len(re.findall(r"^FDT memrsv base=",H,re.M)), len(re.findall(r"^FDT cpu-reg ",H,re.M)))
ck(recount==tuple(map(int,ext.groups()[:4]))==(54,38,0,8), "P11 host ext recount 54/38/0/8", str(recount))
ck(h["evidence"]["F4_chosen_initrd"]=={"end":0xb7fff404,"start":0xb6938000}
   and len(h["evidence"]["F2_reserved_memory"])==54
   and len(h["e6_runtime_contract_v1"]["reserved"])==38,
   "P12 host F4 initrd/F2 54/e6 38")
ck(htext == (S/"tests/host-fdt-v21.txt").read_text(), "P13 fresh host compile == in-record byte-for-byte")

# new v2.1 line-type coverage across the two fresh runs
sys.path.insert(0,str(S)); import probe_parser_v21 as pp
NEW=["fdt_base","fdt_base_host","fdt_bootcpu","fdt_memrsv","fdt_memrsv_trunc","fdt_rsv_node",
     "fdt_rsv_reg","fdt_rsv_flag","fdt_rsv_val","fdt_rsv_str","fdt_initrd","fdt_cpu_reg",
     "fdt_mem_attr","fdt_memreg_trunc","fdt_ext","image","image_absent"]
def hits(sec): return {k for l in sec for k in NEW if pp.P[k].match(l)}
qh, hh = hits(qsec), hits(hsec); covered=qh|hh; uncovered=[k for k in NEW if k not in covered]
ck(qh=={"image"}, "P14 QEMU new-type coverage = image only (AAVMF FDT absent)", str(sorted(qh)))
print(f"     host new types ({len(hh)}): {sorted(hh)}")
print(f"     covered {len(covered)}/17; UNCOVERED by any fresh run: {uncovered}")
ck(len(covered)+len(uncovered)==17, "P15 coverage accounting 17", f"covered={len(covered)} uncovered={uncovered}")

def missing_paths(d, pre=""):
    out=[]
    if isinstance(d,dict):
        for k,v in d.items(): out+=missing_paths(v,f"{pre}.{k}" if pre else k)
    elif d=="missing": out.append(pre)
    return out
qm, hm = missing_paths(q.get("evidence",{})), missing_paths(h.get("evidence",{}))
print(f"     QEMU evidence missing: {qm}\n     host evidence missing: {hm}")
ck("F5_entry_x0" in qm and "F6_abl_load_range" in qm and "F2_reserved_memory" in qm,
   "P16 QEMU missing explicit (x0/F6/F2...)", f"n={len(qm)}")
ck("F5_entry_x0" in hm and "F6_abl_load_range" in hm and "F2_reserved_memory" not in hm,
   "P17 host missing explicit, F2 present", f"n={len(hm)}")

r, v2 = run_cli(Y/"probe-v2-20261211/qemu-probe-section.txt", "v2regress")
ck(r.returncode==0 and v2.get("valid") and v2.get("probe_version")=="2",
   "P18 v2 in-record regression still valid")

# ---- negatives: parser must REFUSE (rc!=0 and valid=false) ----
def neg(name, lines, expect):
    p=O/f"c-neg-{name}.txt"; p.write_text("\n".join(lines)+"\n")
    r,d=run_cli(p, f"neg-{name}")
    errs="; ".join(d.get("errors",[]))
    ck(r.returncode!=0 and d.get("valid") is False and expect in errs,
       f"N {name} refused", f"rc={r.returncode} errors={errs[:220]}")

neg("truncated-midmap", qsec[:40], "truncated")
neg("fnv-mismatch", [re.sub(r"fnv1a32=0x[0-9a-f]+","fnv1a32=0xdeadbeef",l) if l.startswith("[probe-v2/check]") else l for l in qsec], "fnv1a32")
neg("missing-end", qsec[:-1], "no [probe-v2/end]")
neg("missing-check", qsec[:-2]+["[probe-v2/end]"], "no [probe-v2/check]")
neg("lines-before-lie", [re.sub(r"lines_before=\d+","lines_before=61",l) if l.startswith("[probe-v2/check]") else l for l in qsec], "lines_before=61")
# FNV-recomputed forgeries:
neg("forged-conv-pages-refnv", recheck([l.replace("conventional_pages=253066","conventional_pages=999999") for l in qsec]), "conventional_pages=999999")
neg("forged-el-refnv", recheck([l.replace("CurrentEL=0x4 EL=1","CurrentEL=0x4 EL=2") for l in qsec]), "EL=2")
neg("forged-blockio-bytes-refnv", recheck([l.replace("bytes=268435456","bytes=999") for l in qsec]), "bytes=999")
neg("unknown-line-refnv", recheck(qsec[:-2]+["CHIP_ID [REDACTED] trust-me"]+qsec[-2:]), "malformed/unknown")
neg("duplicate-image-refnv", recheck(qsec[:-2]+[next(l for l in qsec if l.startswith("IMAGE "))]+qsec[-2:]), "duplicate")
neg("dropped-image-refnv", recheck([l for l in qsec if not l.startswith("IMAGE ")]), "IMAGE (v2.1)")
neg("host-ext-lie-refnv", recheck([l.replace("rsv_nodes=54","rsv_nodes=53") for l in hsec]), "ext counts")
neg("host-initrd-inverted-refnv", recheck([l.replace("initrd-start=0xb6938000","initrd-start=0xc0000000") for l in hsec]), "initrd end")
neg("host-dropped-rsvnode-refnv", recheck([l for l in hsec if not re.match(r"FDT rsv(-node)? 53\b",l)]), "ext counts")
neg("host-truncated", hsec[:100], "truncated")
neg("double-start", qsec+qsec, "ambiguous")

# ---- limitation demos: self-consistent forgery parser CANNOT see (expected accept) ----
def limitation(name, lines, note):
    p=O/f"c-lim-{name}.txt"; p.write_text("\n".join(lines)+"\n")
    r,d=run_cli(p, f"lim-{name}")
    ck(r.returncode==0 and d.get("valid") is True, f"L {name}: parser ACCEPTS (limitation, not a pass)", note)
    return d
d=limitation("image-base-refnv", recheck([l.replace("IMAGE base=0x7c73a000","IMAGE base=0x10000000") for l in qsec]),
             "IMAGE not cross-checked vs map type1 inside parser")
ck(d["image"]["base"]==0x10000000 and t1[0][1]==0x7c73a000,
   "L external P6 check WOULD catch it (forged 0x10000000 != map type1 0x7c73a000)")
limitation("firmware-rev-refnv", recheck([l.replace("firmware_rev=0x10000","firmware_rev=0x99999") for l in qsec]),
           "no redundant source in log; FNV is transcription-only, not authentication")

n=sum(c for c,_,_ in results)
print(f"\nTOTAL {n}/{len(results)} checks as expected "
      f"(positives+refusals+limitation demos; L lines are documented gaps, not parser passes)")
sys.exit(0 if n==len(results) else 1)
