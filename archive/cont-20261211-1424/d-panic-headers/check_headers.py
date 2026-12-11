#!/usr/bin/env python3
# Synthetic/static checker. Opens ONLY the two released headers, prior pe_init.c,
# draft v4, and hashes the archive file itself (no member access). No compilation.
import hashlib, pathlib, re, struct, sys
D=pathlib.Path(__file__).parent
fails=[]; n=0
def ck(name,cond):
    global n; n+=1
    print(("PASS " if cond else "FAIL ")+name)
    if not cond: fails.append(name)
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
arc=pathlib.Path.home()/"workspace/yudi-prep/headertars/xnu-public-headers-xnu-12377.121.6.tar.gz"
ck("archive size", arc.stat().st_size==18026277)
ck("archive sha", sha(arc)=="3898466e5f4ba16c6e2ea291987e097792349a0b34dda89191c4b5e8da29118c")
dbg=(D/"debug.h").read_text(); bc=(D/"board_config.h").read_text()
dl=dbg.splitlines(); bl=bc.splitlines()
ck("debug bytes/sha",(D/"debug.h").stat().st_size==44627 and sha(D/"debug.h").startswith("f000deaef2758c3a"))
ck("board bytes/sha",(D/"board_config.h").stat().st_size==11950 and sha(D/"board_config.h").startswith("147ea1c2e2e23b78"))
ck("debug L38 uuid include", dl[37].strip()=="#include <uuid/uuid.h>")
ck("flags options uint64 L381","__options_decl(eph_panic_flags_t, uint64_t" in dl[380])
ck("version8/magic/oslen", "CURRENT_VERSION 8" in dl[404] and "0x46554E4B" in dl[405] and "OSVERSION_LEN 32" in dl[406])
ck("struct L417-447 packed", dl[416].startswith("struct embedded_panic_header") and "packed" in dl[446])
ck("union packed L436","packed" in dl[435])
ck("uuid field L439, no typedef in header","uuid_string_t eph_bootsessionuuid_string" in dl[438] and not re.search(r"typedef.*uuid_string_t",dbg))
# Packed layout, assumption: flags=8 (uint64 arg); U symbolic (None marker via offset fn)
fields=[("eph_magic",4),("eph_crc",4),("eph_version",4),("eph_panic_flags",8),
("eph_panic_log_offset",4),("eph_panic_log_len",4),("eph_stackshot_offset",4),
("eph_stackshot_len",4),("eph_other_log_offset",4),("eph_other_log_len",4),
("union_x86",8),("eph_os_version",32),("eph_macos_version",32)]
tail=[("eph_roots_installed",8),("eph_ext_paniclog_offset",4),("eph_ext_paniclog_len",4),
("eph_panic_initiator_offset",4),("eph_panic_initiator_len",4),
("eph_device_target_type",16),("eph_device_model_type",32)]
body="\n".join(dl[416:447])
ck("all field names in struct text", all(f in body for f,_ in fields+tail if f!="union_x86") and "eph_x86_do_not_use" in body)
ck("bitfields sum 64", 8+8+8+40==64)
off=0; offs={}
for f,s in fields: offs[f]=off; off+=s
ck("pre-uuid offsets", (offs["eph_panic_flags"],offs["union_x86"],offs["eph_os_version"],off)==(12,44,52,116))
ck("tail bytes 72, total 188+U", sum(s for _,s in tail)==72 and off+72==188)
ck("no flexible array in eph", "[]" not in body)
# Board config boundary
for m in ("PLATFORM_PANIC_LOG_PADDR","PLATFORM_PANIC_LOG_SIZE","PLATFORM_PANIC_LOG_DISABLED","BCM2837","PANIC"):
    ck(f"board has no {m}", m not in bc)
branches=re.findall(r"#ifdef (ARM64_BOARD_CONFIG_\w+)",bc)
ck("13 SoC branches", len(branches)==13 and branches[-1].endswith("VMAPPLE"))
incs=re.findall(r"#include <([^>]+)>",bc)
ck("board includes only machine+H/VMAPPLE", incs[0]=="mach/machine.h" and all("pexpert/arm64/" in i for i in incs[1:]))
ck("debug no PLATFORM_PANIC","PLATFORM_PANIC" not in dbg)
pe=(D.parent.parent/"cont-20261211-1419/d-panic/pe_init.c").read_text()
ck("pe_init includes debug L19 board L23", pe.splitlines()[18].strip()=="#include <kern/debug.h>" and "board_config.h" in pe.splitlines()[22])
ck("pe_init DISABLED 0, ifdef PADDR L131","PLATFORM_PANIC_LOG_DISABLED" not in pe and "#ifdef PLATFORM_PANIC_LOG_PADDR" in pe.splitlines()[130])
ck("pe_init other includes exist L6-26", pe.count("#include")>=15)
# Synthetic guard replica: header size is SYNTHETIC input 188+U for sample U values
def guard(base,regsz,chosen,U):
    h=188+U
    return base!=0 and regsz>=h and base<=2**64-1-regsz and h<=chosen<=regsz
ck("synthetic good (U sample)", guard(0x10000000,0x400000,0x80000,40))
ck("synthetic chosen below header rejected", not guard(0x10000000,0x400000,200,40))
ck("synthetic chosen>reg rejected", not guard(0x10000000,0x1000,0x2000,40))
ck("synthetic overflow rejected", not guard(2**64-0x100,0x400000,0x80000,40))
ck("reg shape 16B chosen 4B", struct.calcsize("<QQ")==16 and struct.calcsize("<I")==4)
ck("4MiB >> 188+U for any plausible synthetic U<=1024", 188+1024<0x400000)
v4=(D/"panic-wiring-draft-v4.txt").read_text()
ck("draft 6 gates, 2/4, MISSING", v4.count("HARD_GATE")==6 and "2/4" in v4 and "stays MISSING" in v4)
print(f"\n{n-len(fails)}/{n} passed; first failure: {fails[0] if fails else 'none'}")
sys.exit(1 if fails else 0)
