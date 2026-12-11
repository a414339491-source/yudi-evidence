#!/usr/bin/env python3
"""Four-route (+extra) integration tests for probe_parser.py.

Normal routes use the real on-record outputs: QEMU/AAVMF probe section,
the full QEMU serial log (firmware noise around the section), and the
host-test FDT output. Bad samples are synthetic derivatives, labelled as
such; where a defect must be isolated (missing section / malformed line)
the check line is recomputed so only that defect fires.
"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from probe_parser import fnv1a32, PAGE

HERE = Path(__file__).parent; SRC = HERE.parent / "probe-v2-20261211"; T = HERE / "tests"
T.mkdir(exist_ok=True)
qemu = (SRC / "qemu-probe-section.txt").read_text().splitlines()

def recheck(lines):
    body = [l for l in lines if not l.startswith("[probe-v2/check]") and l != "[probe-v2/end]"]
    counted = [l for l in body if l != PAGE]
    return body + [f"[probe-v2/check] lines_before={len(counted)} fnv1a32=0x{fnv1a32(counted):x}",
                   "[probe-v2/end]"]

samples = {}
# truncated: video stops mid memory map, no check/end
samples["truncated"] = qemu[:40]
# checksum wrong: one transcribed digit altered, check line untouched
bad = [l.replace("CNTFRQ_EL0=62500000", "CNTFRQ_EL0=62500008") for l in qemu]
samples["fnv_mismatch"] = bad
# missing section: GOP lines dropped, check recomputed -> only missing fires
samples["missing_gop"] = recheck([l for l in qemu if not l.startswith("GOP ")])
# malformed line: garbled M line, check recomputed
samples["malformed"] = recheck([l.replace("pages=16384", "pages=16x84", 1) if l.startswith("M type=7 start=0x40000000") else l for l in qemu])
# cross-check: map/end sums lying, check recomputed
samples["map_sum_lie"] = recheck([l.replace("conventional_pages=253067", "conventional_pages=253068") for l in qemu])
# trapped MRS shape: try line then nothing (truncation at MPIDR read)
i = qemu.index("MRS try MPIDR_EL1"); samples["mrs_hang"] = qemu[:i + 1]
for name, lines in samples.items():
    (T / f"{name}.txt").write_text("\n".join(lines) + "\n")

CASES = [  # name, input, expect_valid, substring required in errors/summary, extra args
 ("normal_qemu_section", SRC / "qemu-probe-section.txt", True, "errors: none",
  ["--collection-environment", "QEMU 8.2.2 virt/cortex-a72 AAVMF simulation (synthetic values, not yudi)"]),
 ("normal_qemu_serial", SRC / "qemu-serial.log", True, "errors: none",
  ["--collection-environment", "QEMU 8.2.2 virt/cortex-a72 AAVMF simulation (synthetic values, not yudi)"]),
 ("normal_host_fdt", SRC / "host-test-output.txt", True, "errors: none",
  ["--collection-environment", "host test on reference yudi.dtb (edk2 tree, not real device)"]),
 ("truncated", T / "truncated.txt", False, "truncated", []),
 ("fnv_mismatch", T / "fnv_mismatch.txt", False, "fnv1a32=", []),
 ("missing_gop", T / "missing_gop.txt", False, "missing section: GOP", []),
 ("malformed", T / "malformed.txt", False, "malformed/unknown", []),
 ("map_sum_lie", T / "map_sum_lie.txt", False, "conventional_pages=", []),
 ("mrs_hang", T / "mrs_hang.txt", False, "try line present", []),
]

results = []
for name, inp, want_valid, needle, extra in CASES:
    j, s = T / f"{name}.json", T / f"{name}.summary.txt"
    r = subprocess.run([sys.executable, str(HERE / "probe_parser.py"), str(inp),
                        "--json", str(j), "--summary", str(s), *extra],
                       capture_output=True, text=True)
    d = json.loads(j.read_text())
    blob = s.read_text() + " ".join(d["errors"])
    ok = (d["valid"] == want_valid and (r.returncode == 0) == want_valid and needle in blob)
    # isolation: bad samples with recomputed check must not also fail FNV
    if name in ("missing_gop", "malformed", "map_sum_lie") and any("fnv1a32=" in e and "!=" in e for e in d["errors"]):
        ok = False
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {name}: rc={r.returncode} valid={d['valid']} "
          f"section_lines={d['section_lines']} errors={len(d['errors'])}")
    for e in d["errors"]: print(f"     ERROR: {e}")

# field-level assertions on the real QEMU + host outputs
q = json.loads((T / "normal_qemu_section.json").read_text())
h = json.loads((T / "normal_host_fdt.json").read_text())
checks = {
 "qemu check 61/0xdff520d9": q["check"]["lines_before"] == 61 and q["check"]["computed_fnv1a32"] == 0xDFF520D9,
 "qemu cpu EL1/CNTFRQ": q["cpu"]["EL"] == 1 and q["cpu"]["CNTFRQ_EL0"] == 62500000,
 "qemu blockio 2 geometry": [b["bytes"] for b in q["blockio"]["handles"]] == [67108864, 268435456],
 "qemu map 37": q["memory_map"]["entries"] == 37 and len(q["memory_map"]["entries_list"]) == 37,
 "qemu gop BltOnly fb missing in e6": q["gop"]["blt_only"] and q["e6_runtime_contract_v1"]["framebuffer"] == "missing",
 "qemu F2/F5base/chip missing": q["evidence"]["F2_reserved_memory"] == q["evidence"]["F5_fdt_base"] == q["adt_backfill"]["chip_id"] == "missing",
 "host fdt 8 cpu/psci smc/6 regs": h["fdt"]["walk"]["cpu_nodes"] == 8 and h["fdt"]["psci_method"] == "smc" and len(h["fdt"]["memory_regs"]) == 6,
 "host second summary bounds FAIL kept": h["fdt_summaries"][1]["bounds"] == "FAIL, not walked",
 "host check 19/0x27f1ba07": h["check"]["lines_before"] == 19 and h["check"]["computed_fnv1a32"] == 0x27F1BA07,
 "host bootargs len only": h["evidence"]["F4_bootargs_len_only"] == 1052 and h["evidence"]["F4_chosen_initrd"] == "missing",
}
for k, v in checks.items():
    results.append(bool(v)); print(f"{'PASS' if v else 'FAIL'} assert: {k}")
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
