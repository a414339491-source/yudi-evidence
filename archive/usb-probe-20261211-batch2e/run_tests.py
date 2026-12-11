#!/usr/bin/env python3
"""Synthetic tests for usb_probe_design. ALL values invented; no hardware,
no MMIO, nothing here is a board fact or a rate/voltage claim."""
import sys
from usb_probe_design import *

ok = bad = 0
def t(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)

def reg_block(batch, raws=None):
    win, fields = REG_BATCHES[batch]
    lines = [f"USBP begin schema=1 batch={batch} n={len(fields)}"]
    for name, off, *_ in fields:
        lines.append(f"USBP try {name}")
        lines.append(f"USBP reg {name} addr={WINDOWS[win][0]+off:#x} "
                     f"raw={(raws or {}).get(name, 0):#x}")
    lines.append(f"USBP end batch={batch} fields={len(fields)}")
    return lines

def smr_block(n=3):
    lines = [f"USBP begin schema=1 batch=p1b2-smmu-smr n={n}"]
    for i in range(n):
        lines += [f"USBP try smmu_grp{i}",
                  f"USBP smmu-grp {i} smr={i:#x} s2cr={0x400+i:#x}"]
    return lines + [f"USBP end batch=p1b2-smmu-smr fields={n}"]

def cdb_block(absent=(), magic=CDB_MAGIC, identical=1, bcm_slave=5):
    lines = [f"USBP begin schema=1 batch=p1c-cmddb n={len(CDB_NAMES)}",
             "USBP try cmddb_region",
             f"USBP cdb-head version=0x2 magic={magic:#x} fnv1a32=0x1234 "
             f"passes=2 identical={identical}"]
    lines += [f"USBP cdb-rsc {i} slv={5 if i==0 else 0} hdr_off=0 "
              f"data_off=64 cnt=10 ver=1" for i in range(8)]
    for j, name in enumerate(CDB_NAMES):
        if name in absent:
            lines.append(f"USBP cdb-absent {name}"); continue
        slave = 4 if j < 4 else bcm_slave
        lines.append(f"USBP cdb-ent {name} slave={slave} "
                     f"addr={(slave<<16)|0x100+j:#x} len=8 aux_words=2 trunc=0")
        lines += [f"USBP cdb-aux {name} 0 0x1000", f"USBP cdb-aux {name} 1 0x20"]
    data = len(lines) - 2          # minus begin + try
    return lines + [f"USBP end batch=p1c-cmddb fields={data}"]

def vbus_block(obs):
    return ([f"USBP begin schema=1 batch=p0-vbus n={len(obs)}"] + obs +
            [f"USBP end batch=p0-vbus fields={len(obs)}"])

t("design table bounds clean", validate_design() == [])
t("gcc 28 fields, gdscr first and S-direct",
  len(GCC_FIELDS) == 28 and GCC_FIELDS[0][:3] == ("gdscr", 0x49004, "S"))
t("excluded offsets absent (AHB2PHY/CFG_GDSCR/USB3 clkref/PLL state)",
  not EXCLUDED_GCC & {f[1] for f in GCC_FIELDS})
t("gate 6 has no field; P2 items have no batch",
  all(f[3] != 6 for f in GCC_FIELDS + SMMU_IDR_FIELDS)
  and {b[1] for b in BLOCKED} <= {"P2", "P1-blocked", "excluded", "none"})
t("SMR/S2CR at cap inside 1MiB, no TCU/TBU",
  S2CR_BASE + 4*SMMU_N_CAP <= WINDOWS["smmu"][1])

d = parse_usb_block(reg_block("p1a-gcc", {"gdscr": 0x80000000}))
t("gcc synthetic complete", d["complete"] and len(d["records"]) == 28)
d = parse_usb_block(reg_block("p1a-gcc", {"gpll0_alpha": 0x14000,
                                          "gdscr": 0x2}))
t("unexpected HW values = anomalies, still complete",
  d["complete"] and len(d["anomalies"]) == 2)
lines = reg_block("p1a-gcc"); lines[2] = lines[2].replace("0x149004", "0x149008")
t("addr off table rejected", not parse_usb_block(lines)["complete"])
lines = reg_block("p1a-gcc"); del lines[1]
t("reg without try-line rejected", parse_usb_block(lines)["errors"])
lines = reg_block("p1a-gcc")[:8]              # stops after a try-line
d = parse_usb_block(lines)
t("hang: incomplete, field named, partial kept",
  not d["complete"] and d["hung_at"] == "gpll0_l_val" and len(d["records"]) == 3)
lines = reg_block("p1a-gcc"); lines.insert(5, PAGE)
t("page line ignored", parse_usb_block(lines)["complete"])
lines = reg_block("p1a-gcc"); lines[-1] = "USBP end batch=p1a-gcc fields=27"
t("end count lie rejected", parse_usb_block(lines)["errors"])
lines = reg_block("p1a-gcc"); lines[3], lines[4] = lines[4], lines[3]
t("reordered/unanswered try rejected", parse_usb_block(lines)["errors"])
t("unknown/P2 batch refused", parse_usb_block(
    ["USBP begin schema=1 batch=p2-i2c-ack n=1"])["errors"])
t("idr batch complete", parse_usb_block(reg_block("p1b1-smmu-idr"))["complete"])
t("smr n=3 complete, raw kept", parse_usb_block(smr_block())["complete"])
t("smr n over cap rejected",
  parse_usb_block(smr_block(121))["errors"])
lines = smr_block(); del lines[3:5]
lines[-1] = "USBP end batch=p1b2-smmu-smr fields=2"
t("missing group rejected", parse_usb_block(lines)["errors"])

d = parse_usb_block(cdb_block())
t("cmddb synthetic complete, 10 names",
  d["complete"] and len(d["records"]["ent"]) == 10)
d = parse_usb_block(cdb_block(absent=("CN0",), identical=0))
t("absent name + non-identical passes = anomalies",
  d["complete"] and len(d["anomalies"]) == 2)
d = parse_usb_block(cdb_block(bcm_slave=4))
t("BCM name on wrong slave flagged, not discarded",
  d["complete"] and any("BCM" in a for a in d["anomalies"]))
t("bad magic flagged", parse_usb_block(cdb_block(magic=0xdead))["anomalies"])
lines = cdb_block(); lines = [l for l in lines if "cdb-aux SN2 1" not in l]
lines[-1] = f"USBP end batch=p1c-cmddb fields={len(lines)-3}"
t("missing aux word rejected", parse_usb_block(lines)["errors"])
lines = ["USBP begin schema=1 batch=p1c-cmddb n=10", "USBP try cmddb_region",
         "USBP cdb-error bounds", "USBP end batch=p1c-cmddb fields=1"]
d = parse_usb_block(lines)
t("on-device bounds stop is a valid, empty result",
  d["complete"] and d["records"]["error"] == "bounds")

d = parse_usb_block(vbus_block(
    ["USBP vbus cond=no-peripheral mv=0 ma=na online=na",
     "USBP vbus cond=peripheral mv=5000 ma=120 online=yes"]))
t("vbus complete", d["complete"] and not d["anomalies"])
d = parse_usb_block(vbus_block(
    ["USBP vbus cond=peripheral mv=300 ma=na online=no"]))
t("peripheral but no VBUS = gate-5 anomaly", d["complete"] and d["anomalies"])
t("vbus transcription bound", parse_usb_block(vbus_block(
    ["USBP vbus cond=charger mv=99000 ma=na online=na"]))["errors"])
t("malformed line explicit", parse_usb_block(
    reg_block("p1b1-smmu-idr")[:-1] + ["USBP reg ???",
    "USBP end batch=p1b1-smmu-idr fields=3"])["errors"])
t("line buffer: every synthetic line < 256 B",
  all(len(l) < 256 for l in reg_block("p1a-gcc") + cdb_block() + smr_block()))
# transcription cost, stated not hidden: 22 lines/page in v2.1
pages = -(-(2*SMMU_N_CAP + 2) // 22)
t(f"smr at cap = {2*SMMU_N_CAP+2} lines / {pages} pages (budget item)", pages == 11)

print(f"\n{ok}/{ok+bad} PASS" + ("" if not bad else f"  {bad} FAIL"))
sys.exit(1 if bad else 0)
