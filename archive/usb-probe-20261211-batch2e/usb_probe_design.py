#!/usr/bin/env python3
"""yudi USB read-only probe ITEMS: design descriptor + host parser (2026-12-11).

DESIGN ONLY. Default NOT compiled into any probe; every batch below needs a
separate approval before it may run on a device. This file contains no MMIO,
I2C, SPMI, glink or RPMh access of any kind, and no write path: it is a field
table, bounds checks over that table, and a parser for the lines a future
approved probe would emit. USB 0/1, DO NOT BOOT, nothing device-verified.

Why separate batches: probe v2.1 (adt-probe-batch2-20261211) is strictly
zero-MMIO. "Read-only" is not one risk class:
  P0  external observation, no SoC transaction (but plugging a peripheral
      in is itself a state change / charger negotiation, so the condition
      is recorded and the scenario still needs approval);
  P1  plain register/memory reads believed to have no clear-on-read in the
      in-case semantics -- still first-MMIO risk: an unclocked/uncollapsed
      domain, XPU or wrong mapping attribute can fault or hang the probe,
      which is why every read is preceded by a flushed try-line and the
      windows are split so a hang isolates one window;
  P2  reads that are transactions with side effects (I2C ACK needs GENI
      setup + transfer-command WRITES and puts START/address on the bus;
      PMIC GPIO needs SPMI arbiter command writes; glink needs a channel
      open). P2 items are listed as BLOCKED with no line type and no field
      table entry: they may not be smuggled in as "just a read".

Sources (all in-case, no new offsets invented):
  usb-gates-20261211-1334/report.txt      six gates, SE5/rails/SID/VBUS
  continue-20261211-1309/c-usb-u2         GCC candidate list + exclusions
  cont-20261211-1329/c-display-usb        GPLL0 LUCID_OLE candidate list
  keyboard-cmddb-20261211                 CMD DB format + snapshot spec
  ufs-smmu-20261211                       SMMU IDR/SMR, no TCU/TBU window
  adt-probe-batch2-20261211               v2.1 line/FNV/paging conventions,
                                          GCC window 0x100000/0x1f4200
Tag S = stock FDT direct, M = mainline one source, P = public architecture.
Exclusions from 1309 are honoured, not relitigated: CFG_GDSCR 0x49008, DFSR,
AHB2PHY BCR 0x7a000 (existence unproven, separate ruling), USB3 clkref
0x9c010 (registered only), GPLL0 STATE/STATUS (not in the 1329 candidate
list), DWC3/QSCRATCH/PHY registers (clock/GDSC/AHB2PHY unknown, interrupt
clear-on-read semantics unproven), SMMU TCU/TBU/CB/ACTLR, RPMh RSC/TCS
windows (other processors' drv windows, XPU/ownership unknown).
"""
import re

SCHEMA = 1
PAGE = "-- page: press any key (auto in 10s) --"   # v2.1, uncounted

WINDOWS = {  # name: (base, size, source)
    "gcc":   (0x00100000, 0x1F4200, "M"),   # GDSC addr inside is S-direct
    "smmu":  (0x15000000, 0x100000, "S"),
    "cmddb": (0x80860000, 0x020000, "S"),   # aop_cmd_db_region, no-map
}

# P1a: GCC, in read order. GDSCR first: it is the only S-direct address in
# the window, so a hang there indicts the window/mapping, not an M offset.
# (field, offset, source, gate, answers)
GCC_FIELDS = [
    ("gdscr",            0x49004, "S", 2, "ABL power-domain state"),
    ("gpll0_mode",       0x00000, "M", 2, "OUTCTRL/LOCK_DET (decode2)"),
    ("gpll0_opmode",     0x00004, "M", 2, "RUN or not"),
    ("gpll0_l_val",      0x00010, "M", 2, "L[15:0]; CAL fields not decoded"),
    ("gpll0_alpha",      0x00014, "M", 2, "alpha 16b; high bits = anomaly"),
    ("gpll0_user_ctl",   0x00018, "M", 2, "postdiv code [13:10]"),
    ("gpll0_vote",       0x62018, "M", 2, "enable vote BIT0"),
    ("cbcr_master",      0x49018, "M", 2, "ABL clock state / BUSY refusal"),
    ("cbcr_sleep",       0x49020, "M", 2, "ABL clock state"),
    ("cbcr_mock_utmi",   0x49024, "M", 2, "ABL clock state"),
    ("cbcr_cfg_noc",     0x49084, "M", 2, "ABL state + HWCG BIT1"),
    ("cbcr_aggre",       0x49088, "M", 2, "ABL state + HWCG BIT1"),
    ("clkref_en",        0x9C00C, "M", 2, "clkref BIT0 existing state"),
    ("rcg_master_cmd",   0x49028, "M", 2, "root off / update"),
    ("rcg_master_cfg",   0x4902C, "M", 2, "src/hid/mode ABL left behind"),
    ("rcg_master_m",     0x49030, "M", 2, "M (table says unused; raw only)"),
    ("rcg_master_n",     0x49034, "M", 2, "N (raw only)"),
    ("rcg_master_d",     0x49038, "M", 2, "D (raw only)"),
    ("rcg_mock_cmd",     0x49040, "M", 2, "mock UTMI root state"),
    ("rcg_mock_cfg",     0x49044, "M", 2, "mock src/hid"),
    ("mock_postdiv",     0x49058, "M", 2, "raw only; decode unproven"),
    ("bcr_usb30_prim",   0x49000, "M", 2, "reset asserted? (BIT0, 1329)"),
    ("bcr_qusb2phy",     0x22000, "M", 2, "PHY reset asserted?"),
    # Gate 1, the only part readable without a bus transaction: whether the
    # repeater's I2C bus clocks are even on. 0x27610 is named by offset --
    # 1334 lists the field, the CBCR identification is pattern, not proof.
    ("se5_27610",        0x27610, "M", 1, "SE5 branch state (offset-named)"),
    ("se5_rcg_cmd",      0x27618, "M", 1, "SE5 RCG cmd (DFS part; no DFSR)"),
    ("se5_m_ahb_halt",   0x27004, "M", 1, "wrap0 m-AHB halt"),
    ("se5_s_ahb_halt",   0x27008, "M", 1, "wrap0 s-AHB halt"),
    ("qup_vote",         0x62008, "M", 1, "shared vote; SE5 BIT15, AHB 6/7"),
]
EXCLUDED_GCC = {0x49008, 0x7A000, 0x9C010, 0x00008, 0x0000C}

# P1b is two approvals on purpose. DT override groups=120 is not hardware
# proof and the in-case SMMU piece deliberately does not decode raw IDR bits
# offline-blind (EXIDS moves the SMR valid indication). So P1b1 reads IDR0/1
# only; N for P1b2 is fixed offline from that read, capped at 120, and the
# probe emits every group raw (no on-device valid-filtering = no guessed
# decode). Same snapshot answers UFS SID 0xe0 and USB SID 0.
SMMU_IDR_FIELDS = [
    ("smmu_idr0", 0x20, "P", 4, "stream matching / EXIDS / geometry"),
    ("smmu_idr1", 0x24, "P", 4, "banks/groups as built"),
]
SMR_BASE, S2CR_BASE, SMMU_N_CAP = 0x800, 0xC00, 120

# P1c: CMD DB. 128 KiB cannot be screen-transcribed and the probe writes no
# storage, so the design is bounded on-device extraction, not a dump: read
# the region twice into RAM, byte-compare (AOP staticness unproven; mismatch
# = discard, per keyboard-cmddb spec), emit header + all 8 rsc headers +
# exactly these names. Extraction must reuse the se13_cmddb bounds rules
# (every offset/count/aux checked vs 0x20000, duplicate name refused);
# a bounds failure emits cdb-error and stops, never a partial guess.
# CXO resource name is unproven in-case, so it is absent, not guessed.
# Rail *state* has no field: RPMh/SPMI state reads are P2/XPU, see BLOCKED.
CDB_NAMES = ["ldob5", "ldoc10", "smpb10", "ldob2",          # gate 3 rails
             "SN2", "SN0", "SH0", "MC0", "ACV", "CN0"]       # BCM, 1334
CDB_MAGIC = 0x0C0330DB        # bytes db 30 03 0c, le32
CDB_HDR, CDB_RSC, CDB_AUX_WORDS_CAP = 144, 8, 4              # aux <=16 B shown

VBUS_CONDS = ("no-peripheral", "peripheral", "charger")
VBUS_N_CAP = 8

BLOCKED = [  # (item, class, why) -- no line type exists for any of these
    ("i2c_ack_4f_repeater", "P2", "GENI setup+command writes; START/addr "
     "on bus may wake or latch an unidentified part; clocks may need enabling"),
    ("i2c_ack_42_fsa4480", "P2", "same bus, role unproven; probing it is "
     "not evidence it is in the USB2 path"),
    ("pm8350c_gpio7_level", "P2", "SPMI arbiter command writes, not a load"),
    ("adsp_charger_glink", "P2", "channel open is a transaction; UCSI "
     "client behaviour in our chain unknown"),
    ("rail_state_rpmh", "P2", "TCS/RSC windows: ownership + XPU unknown"),
    ("se5_geni_status", "P1-blocked", "GENI offsets not in-case; also "
     "meaningless/unsafe until P1a shows SE5 clocks on"),
    ("tlmm_gpio206_207", "P1-blocked", "TLMM pin-status offsets not in-case"),
    ("dwc3_phy_qscratch", "excluded", "GDSC/clock/AHB2PHY unknown; "
     "interrupt clear-on-read unproven"),
    ("smmu_tcu_tbu_cb", "excluded", "ufs-smmu v1: no window; CB geometry "
     "and fault-register semantics unproven"),
    ("xhci_abi_gate6", "none", "no probe field can answer gate 6"),
]

BATCHES = ("p0-vbus", "p1a-gcc", "p1b1-smmu-idr", "p1b2-smmu-smr", "p1c-cmddb")
REG_BATCHES = {"p1a-gcc": ("gcc", GCC_FIELDS),
               "p1b1-smmu-idr": ("smmu", SMMU_IDR_FIELDS)}


def validate_design():
    """Bounds-check the table itself. Returns a list of errors (empty = ok)."""
    e = []
    for batch, (win, fields) in REG_BATCHES.items():
        base, size, _ = WINDOWS[win]
        seen_n, seen_o = set(), set()
        for name, off, src, gate, _ans in fields:
            if name in seen_n: e.append(f"{batch}: duplicate field {name}")
            if off in seen_o: e.append(f"{batch}: duplicate offset {off:#x}")
            seen_n.add(name); seen_o.add(off)
            if off % 4 or off < 0 or off + 4 > size:
                e.append(f"{batch}: {name} {off:#x} unaligned/outside {win}")
            if src not in "SMP" or gate not in (1, 2, 3, 4, 5):
                e.append(f"{batch}: {name} bad source/gate")
            if win == "gcc" and off in EXCLUDED_GCC:
                e.append(f"{batch}: {name} is an excluded offset")
    _b, size, _ = WINDOWS["smmu"]
    for nm, off in (("smr", SMR_BASE), ("s2cr", S2CR_BASE)):
        if off + 4 * SMMU_N_CAP > size or off % 4:
            e.append(f"smmu {nm} array at cap leaves the window")
    if SMR_BASE + 4 * SMMU_N_CAP > S2CR_BASE:
        e.append("SMR array at cap overlaps S2CR")
    _b, csize, _ = WINDOWS["cmddb"]
    if CDB_HDR > csize or len(set(CDB_NAMES)) != len(CDB_NAMES):
        e.append("cmddb header/names bad")
    if any(len(n) > 8 for n in CDB_NAMES):
        e.append("cmddb name longer than the 8-byte id")
    if any(b[0] in {f[0] for f in GCC_FIELDS} for b in BLOCKED):
        e.append("a blocked item leaked into the field table")
    return e


# ---- line types -------------------------------------------------------------
# v2.1 conventions: counted lines inside [probe-v2/start]..[probe-v2/end],
# FNV-1a/32 over "line\n", page lines uncounted, tiny formatter has no width
# specs so hex is 1-8 lowercase digits, line buffer 256 B. The v2.1 parser
# rejects unknown lines, so these types and a probe that emits them must be
# adopted together under the same approval; nothing here is emitted today.
H = r"0x([0-9a-f]{1,8})"
P = {
 "begin": re.compile(rf"^USBP begin schema=(\d+) batch=(\S+) n=(\d+)$"),
 "try":   re.compile(r"^USBP try (\S+)$"),
 "reg":   re.compile(rf"^USBP reg (\S+) addr={H} raw={H}$"),
 "grp":   re.compile(rf"^USBP smmu-grp (\d+) smr={H} s2cr={H}$"),
 "cdb_head": re.compile(rf"^USBP cdb-head version={H} magic={H} "
                        rf"fnv1a32={H} passes=(\d+) identical=(\d+)$"),
 "cdb_rsc": re.compile(r"^USBP cdb-rsc (\d+) slv=(\d+) hdr_off=(\d+) "
                       r"data_off=(\d+) cnt=(\d+) ver=(\d+)$"),
 "cdb_ent": re.compile(rf"^USBP cdb-ent (\S+) slave=(\d+) addr={H} "
                       r"len=(\d+) aux_words=(\d+) trunc=(\d+)$"),
 "cdb_absent": re.compile(r"^USBP cdb-absent (\S+)$"),
 "cdb_aux": re.compile(rf"^USBP cdb-aux (\S+) (\d+) {H}$"),
 "cdb_error": re.compile(r"^USBP cdb-error (magic|bounds|duplicate|mismatch)$"),
 "vbus":  re.compile(r"^USBP vbus cond=(\S+) mv=(\d+) ma=(\d+|na) "
                     r"online=(yes|no|na)$"),
 "end":   re.compile(r"^USBP end batch=(\S+) fields=(\d+)$"),
}


def parse_usb_block(lines):
    """Parse one USBP block (lines only; caller strips the v2.1 section).

    Malformed transcription is an error; an unexpected *hardware* value is
    an anomaly, never an error -- real evidence must not be discarded for
    disagreeing with the model. A block that stops after a try-line is
    reported incomplete with that field named (the hang locator), and the
    partial records are preserved."""
    d = {"schema": "yudi-usb-probe/1", "batch": None, "records": {},
         "anomalies": [], "errors": [], "complete": False, "hung_at": None}
    rows = [l for l in lines if l != PAGE and l != ""]
    err, anom = d["errors"].append, d["anomalies"].append
    if not rows:
        err("empty USBP block"); return d
    m = P["begin"].match(rows[0])
    if not m:
        err(f"first line is not USBP begin: {rows[0]!r}"); return d
    schema, batch, n = int(m.group(1)), m.group(2), int(m.group(3))
    d["batch"], d["n"] = batch, n
    if schema != SCHEMA: err(f"schema {schema} != {SCHEMA}")
    if batch not in BATCHES:
        err(f"unknown batch {batch!r} (P2/blocked items have no batch)")
        return d
    if batch in REG_BATCHES and n != len(REG_BATCHES[batch][1]):
        err(f"n={n} but {batch} table has {len(REG_BATCHES[batch][1])}")
    if batch == "p1b2-smmu-smr" and not 1 <= n <= SMMU_N_CAP:
        err(f"smmu n={n} outside 1..{SMMU_N_CAP}")
    if batch == "p0-vbus" and not 1 <= n <= VBUS_N_CAP:
        err(f"vbus n={n} outside 1..{VBUS_N_CAP}")
    if batch == "p1c-cmddb" and n != len(CDB_NAMES):
        err(f"cmddb n={n} != {len(CDB_NAMES)} names")

    body, end = rows[1:], None
    if body and P["end"].match(body[-1]):
        end, body = P["end"].match(body[-1]), body[:-1]
    pending, data = None, 0
    for line in body:
        hit = [(k, p.match(line)) for k, p in P.items() if p.match(line)]
        if len(hit) != 1:
            err(f"malformed/ambiguous line: {line!r}"); continue
        k, g = hit[0][0], hit[0][1].groups()
        if k == "try":
            if pending: err(f"try {g[0]} while {pending} unanswered")
            pending = g[0]; continue
        if k in ("begin", "end"):
            err(f"{k} line inside block"); continue
        data += 1
        if k == "reg":
            name, addr, raw = g[0], int(g[1], 16), int(g[2], 16)
            if pending != name: err(f"reg {name} without its try-line")
            pending = None
            if batch not in REG_BATCHES: err(f"reg line in {batch}"); continue
            win, fields = REG_BATCHES[batch]
            tab = {f[0]: f for f in fields}
            if name not in tab: err(f"field {name} not in {batch} table"); continue
            if name in d["records"]: err(f"duplicate field {name}"); continue
            want = WINDOWS[win][0] + tab[name][1]
            if addr != want: err(f"{name} addr {addr:#x} != table {want:#x}")
            d["records"][name] = {"addr": addr, "raw": raw,
                                  "source": tab[name][2], "gate": tab[name][3]}
        elif k == "grp":
            i = int(g[0])
            if pending != f"smmu_grp{i}": err(f"grp {i} without its try-line")
            pending = None
            if batch != "p1b2-smmu-smr": err(f"grp line in {batch}"); continue
            if not 0 <= i < n: err(f"grp {i} outside n={n}"); continue
            if i in d["records"]: err(f"duplicate grp {i}"); continue
            d["records"][i] = {"smr": int(g[1], 16), "s2cr": int(g[2], 16)}
        elif k == "vbus":
            pending = None
            if batch != "p0-vbus": err(f"vbus line in {batch}"); continue
            cond, mv = g[0], int(g[1])
            if cond not in VBUS_CONDS: err(f"vbus cond {cond!r}"); continue
            if mv > 30000: err(f"vbus mv={mv} implausible transcription"); continue
            d["records"].setdefault("obs", []).append(
                {"cond": cond, "mv": mv,
                 "ma": None if g[2] == "na" else int(g[2]), "online": g[3]})
            if cond == "peripheral" and mv < 4000:
                anom(f"peripheral attached but VBUS {mv} mV: gate 5 stays shut")
        elif k.startswith("cdb_"):
            if batch != "p1c-cmddb": err(f"{k} line in {batch}"); continue
            _cdb(d, k, g, err, anom)
            if k in ("cdb_head", "cdb_error"): pending = None
    d["hung_at"] = pending
    if end is None:
        err("no USBP end line" + (f"; stopped at try {pending}" if pending else ""))
        return d
    if end.group(1) != batch: err("end batch mismatch")
    if int(end.group(2)) != data:
        err(f"end fields={end.group(2)} but {data} data lines")
    if pending: err(f"end reached with try {pending} unanswered")
    _completeness(d, batch, n, err, anom)
    d["complete"] = not d["errors"]
    return d


def _cdb(d, k, g, err, anom):
    r = d["records"]
    if k == "cdb_head":
        if "head" in r: err("duplicate cdb-head"); return
        r["head"] = {"version": int(g[0], 16), "magic": int(g[1], 16),
                     "fnv1a32": int(g[2], 16), "passes": int(g[3]),
                     "identical": int(g[4])}
        if r["head"]["magic"] != CDB_MAGIC: anom("CMD DB magic mismatch")
        if r["head"]["passes"] != 2 or not r["head"]["identical"]:
            anom("two passes not identical: snapshot must be discarded")
    elif k == "cdb_rsc":
        i = int(g[0])
        if not 0 <= i < CDB_RSC: err(f"cdb-rsc {i} out of range"); return
        rsc = r.setdefault("rsc", {})
        if i in rsc: err(f"duplicate cdb-rsc {i}"); return
        rsc[i] = dict(zip(("slv", "hdr_off", "data_off", "cnt", "ver"),
                          map(int, g[1:])))
        if CDB_HDR + rsc[i]["hdr_off"] > WINDOWS["cmddb"][1]:
            anom(f"rsc {i} hdr_off leaves the region")
    elif k in ("cdb_ent", "cdb_absent"):
        name = g[0]
        if name not in CDB_NAMES: err(f"cdb name {name} not requested"); return
        ent = r.setdefault("ent", {})
        if name in ent: err(f"duplicate cdb name {name}"); return
        if k == "cdb_absent":
            ent[name] = None; anom(f"{name} absent from CMD DB"); return
        slave, addr, ln, words, trunc = (int(g[1]), int(g[2], 16),
                                         int(g[3]), int(g[4]), int(g[5]))
        if words > CDB_AUX_WORDS_CAP or words != min(-(-ln // 4), CDB_AUX_WORDS_CAP):
            err(f"{name} aux_words={words} inconsistent with len={ln}")
        if bool(trunc) != (ln > 4 * CDB_AUX_WORDS_CAP):
            err(f"{name} trunc flag inconsistent with len={ln}")
        ent[name] = {"slave": slave, "addr": addr, "len": ln,
                     "aux_words": words, "trunc": trunc, "aux": {}}
        if addr == 0: anom(f"{name} addr 0")
        if ((addr >> 16) & 7) != slave: anom(f"{name} addr slave bits != slave")
        if name in CDB_NAMES[4:] and (slave != 5 or ln < 8):
            anom(f"{name} expected BCM slave 5 aux>=8, got {slave}/{ln}")
    elif k == "cdb_aux":
        name, i = g[0], int(g[1])
        ent = r.get("ent", {}).get(name)
        if not ent: err(f"cdb-aux for unknown/absent {name}"); return
        if not 0 <= i < ent["aux_words"]: err(f"{name} aux {i} out of range"); return
        if i in ent["aux"]: err(f"duplicate {name} aux {i}"); return
        ent["aux"][i] = int(g[2], 16)
    elif k == "cdb_error":
        r["error"] = g[0]; anom(f"on-device extraction stopped: {g[0]}")


def _completeness(d, batch, n, err, anom):
    r = d["records"]
    if batch in REG_BATCHES:
        want = [f[0] for f in REG_BATCHES[batch][1]]
        if list(r) != want:
            err(f"field set/order != table (got {len(r)}/{len(want)})")
        if batch == "p1a-gcc" and len(r) == len(want):
            if r["gpll0_alpha"]["raw"] >> 16:
                anom("GPLL0 alpha high bits set: decode2 refuses a rate")
            if r["gdscr"]["raw"] & 0x6:
                anom("GDSCR HW-control/override set: 1309 piece refuses")
    elif batch == "p1b2-smmu-smr":
        if sorted(r) != list(range(n)): err(f"groups != 0..{n-1}")
    elif batch == "p0-vbus":
        if len(r.get("obs", [])) != n: err("vbus observations != n")
    elif batch == "p1c-cmddb" and "error" not in r:
        if "head" not in r or sorted(r.get("rsc", {})) != list(range(CDB_RSC)):
            err("cmddb head/8 rsc headers incomplete")
        if list(r.get("ent", {})) != CDB_NAMES:
            err("cmddb names set/order != requested")
        for name, ent in r.get("ent", {}).items():
            if ent and sorted(ent["aux"]) != list(range(ent["aux_words"])):
                err(f"{name} aux words incomplete")
