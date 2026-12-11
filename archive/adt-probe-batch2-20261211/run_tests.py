#!/usr/bin/env python3
"""Batch2 tests: low-io host C, pinned-generator refusal (actual module),
probe v2.1 parser on host/QEMU/v2-regression + synthetic bad samples."""
import json, struct, subprocess, sys
from pathlib import Path
D = Path(__file__).parent; Y = D.parent
fails = total = 0
def ck(c, n, extra=""):
    global fails, total; total += 1
    print(("ok   " if c else "FAIL ") + n + (f"  {extra}" if extra else ""))
    if not c: fails += 1

r = subprocess.run(["gcc","-std=c11","-Wall","-Wextra","-Werror","-O2","-o","/tmp/lowio-test",
                    str(D/"yudi_low_io.c"), str(D/"yudi_low_io_test.c")], capture_output=True, text=True)
ck(r.returncode == 0, "low-io gcc -Werror", r.stderr.strip()[:200])
r = subprocess.run(["/tmp/lowio-test"], capture_output=True, text=True)
print(r.stdout, end="")
ck(r.returncode == 0, "low-io host tests", r.stdout.strip().splitlines()[-1])

# Pinned generator itself, not a mirror: arm_io_window on synthetic FdtNodes
sys.path.insert(0, str(Y/"darwinboot-src/src/core/scripts"))
from unixnu import devicetree as dt
def entry(name, base, size):
    root = dt.FdtNode("", None, {"#address-cells": struct.pack(">I",2),
                                  "#size-cells": struct.pack(">I",2)})
    soc = dt.FdtNode("soc", root, {"#address-cells": struct.pack(">I",2),
                                   "#size-cells": struct.pack(">I",2), "ranges": b""})
    return dt.FdtNode(name, soc, {"reg": struct.pack(">IIII", 0, base, 0, size)})
for name, base, size in [("se13",0xa94000,0x4000),("gcc-ufs",0x187000,0x1000),
                         ("clkref",0x19c000,0x1000),("se4",0x990000,0x4000)]:
    try:
        dt.arm_io_window([entry("intc",0x17100000,0x10000), entry(name,base,size)])
        ck(False, f"generator refuses intc+{name}")
    except Exception as e:
        ck("non-zero base" in str(e), f"generator refuses intc+{name}", str(e))
ck(dt.arm_io_window([entry("intc",0x17100000,0x10000)]) == (0x17000000, 0x1000000),
   "generator control intc alone", str(dt.arm_io_window([entry('intc',0x17100000,0x10000)])))
# reg-less metadata node is invisible to the window (why pong-touch needs a fork)
bare = entry("touch", 0, 0); bare.properties = {"spi-base": struct.pack(">Q", 0x990000)}
ck(dt.arm_io_window([entry("intc",0x17100000,0x10000), bare])[0] == 0x17000000,
   "reg-less node ignored by arm_io_window")
props = dt.hardware_properties(bare, {}, 0x17000000)
ck(props == [], "whitelist drops spi-base entirely", str(props))

sys.path.insert(0, str(D))
import probe_parser_v21 as pp
def parse(text, meta=None): return pp.Parser(text, meta or {}).parse()
host = (D/"tests/host-fdt-v21.txt").read_text()
d = parse(host, {"collection_environment": "host reference DTB, not device"})
(D/"tests/host-fdt-v21.json").write_text(json.dumps(d, indent=1, ensure_ascii=False)+"\n")
f = d["fdt_summaries"][0]; ev = d["evidence"]
ck(d["valid"] and d["probe_version"] == "2.1", "host v2.1 valid", str(d["errors"]))
ck(f["ext"] == {"rsv_nodes":54,"rsv_regs":38,"memrsv":0,"cpu_regs":8,"initrd":"both"},
   "host ext 54/38/0/8/both", str(f["ext"]))
ck(len(ev["F2_reserved_memory"]) == 54 and len(d["e6_runtime_contract_v1"]["reserved"]) == 38,
   "F2 54 nodes, e6 reserved 38 fixed ranges")
dyn = ev["E2_dynamic_pools"]["requested"]
ck(len(dyn) == 16 and ev["E2_dynamic_pools"]["allocated_addresses"] == "missing",
   "E2: 16 dynamic requested, allocated still missing", str(len(dyn)))
ck(ev["F4_chosen_initrd"] == {"end":0xb7fff404,"start":0xb6938000}, "F4 initrd cells", str(ev["F4_chosen_initrd"]))
ck(any(x.get("label") == "cont_splash_region" and x["reg"] == [{"base":0xb8000000,"size":0x2b00000}]
       for x in ev["F3_overlay_splash_rdump"]), "F3 cont_splash [0xb8000000,+0x2b00000)")
ck(ev["F5_fdt_base"] == "missing" and ev["F5_entry_x0"] == "missing", "host base/x0 missing, not host pointer")
ck(f["memory_attrs"] == {"ddr_manufacturer_id":0xff,"ddr_device_type":8,"ddr_size":0xc}
   and f["boot_cpuid_phys"] == 0 and len(f["cpu_regs"]) == 8, "ddr attrs/bootcpu/cpu regs")
ck(ev["F6_abl_load_range"] == "missing" and ev["E4_reuse_protection"] == "missing", "F6/E4 stay missing")

q = parse((D/"tests/qemu-serial-v21.log").read_text(errors="replace"),
          {"collection_environment": "QEMU AAVMF simulation"})
(D/"tests/qemu-v21.json").write_text(json.dumps(q, indent=1, ensure_ascii=False)+"\n")
ck(q["valid"] and q["image"]["base"] == 0x7c73a000 and q["image"]["size"] == 155648,
   "QEMU v2.1 valid + IMAGE", f"{q['errors']} {q.get('image')}")
ck(q["fdt_summaries"][0]["present"] is False, "QEMU AAVMF FDT absent (as v2)")

old = parse((Y/"probe-v2-20261211/qemu-probe-section.txt").read_text())
ck(old["valid"] and old["probe_version"] == "2" and old["evidence"]["F2_reserved_memory"] == "missing",
   "v2 regression still valid, F2 missing", str(old["errors"]))
oldh = parse((Y/"probe-v2-20261211/host-test-output.txt").read_text())
ck(oldh["valid"], "v2 host regression valid", str(oldh["errors"]))

def recheck(lines):
    lines = [l for l in lines if not l.startswith("[probe-v2/check]") and l != "[probe-v2/end]"]
    return "\n".join(lines + [f"[probe-v2/check] lines_before={len(lines)} fnv1a32=0x{pp.fnv1a32(lines):x}",
                              "[probe-v2/end]"]) + "\n"
lines = host.strip().split("\n")
bad = parse(recheck([l.replace("rsv_nodes=54", "rsv_nodes=53") for l in lines]))
ck(not bad["valid"] and any("ext counts" in e for e in bad["errors"]), "bad: ext count lie", str(bad["errors"][:1]))
bad = parse(recheck([l.replace("initrd-end=0xb7fff404", "initrd-end=0x1000") for l in lines]))
ck(not bad["valid"] and any("initrd end" in e for e in bad["errors"]), "bad: initrd end<start")
bad = parse(recheck([l for l in lines if not l.startswith("FDT rsv-node 10 ")]))
ck(not bad["valid"], "bad: dropped rsv-node", str(bad["errors"][:2]))
ql = (D/"tests/qemu-serial-v21.log").read_text(errors="replace")
s = ql[ql.index("[probe-v2/start]"):].strip().split("\n")
s = [pp.ANSI.sub("", l).rstrip("\r") for l in s]
s = [l for l in s if l != pp.PAGE]
s = s[:s.index("[probe-v2/end]")+1]
bad = parse(recheck([l for l in s if not l.startswith("IMAGE ")]))
ck(not bad["valid"] and any("IMAGE" in e for e in bad["errors"]), "bad: v2.1 uefi without IMAGE", str(bad["errors"][:2]))

print(f"{total-fails}/{total} passed")
sys.exit(1 if fails else 0)
