#!/usr/bin/env python3
"""UNAPPROVED, offline, synthetic-only evidence gate for a DT panic region.

Self-written 2026-12-11 from two local reports only:
  cont-20261211-1419/d-panic/report.txt
  cont-20261211-1419/a-pr-report.txt

It reads no archive, touches no device, changes no configuration, and
contains no yudi interval, header size, or PLATFORM_PANIC_LOG_PADDR value.
A passing result means only that a *synthetic* evidence bundle is internally
complete. Formal authorization is always STOP_UNAPPROVED in this version;
non-synthetic bundles are refused outright. Approving any real use would
require a separately reviewed version, not flipping a field in the input.

Fail-closed facts encoded (per the two reports):
* Normal XNU startup bzeroes [reg[0], reg[0] + chosen_size); the previous
  panic magic is only printf'd and then cleared. Readback must therefore be
  completed before / outside the next XNU boot. The SHMC/BTRC/lookup-failure
  early exits are not a readback path to rely on.
* A ramoops region having existed proves neither ownership nor clearability;
  ramoops reuse is rejected, not re-labelled.
* A candidate interval is not ownership evidence. Dot post 7612041724
  (first-gate candidate, per the parent task) was NOT directly pulled or
  checked by this line and is pending E-line reconciliation; nothing from
  it is encoded here. Whatever it proposes, region.evidence_level must be
  "proven_ownership" with all sub-evidence below, or the gate hard-stops.
* XNU reg is 2 x 64-bit native (little-endian here) = 16 B and chosen size
  is 1 x 32-bit = 4 B. A Linux 2+2-cell reg is also 16 B, so length proves
  nothing: provenance must be explicit AND the XNU-decoded values must equal
  the independently evidenced interval exactly.
* Item (3) embedded_panic_header size and item (4) whether
  PLATFORM_PANIC_LOG_PADDR is defined for the target are unclosed in the
  reports. Missing / guessed / unhashed evidence for either is a hard stop.
  If (4) were ever closed as "defined", this DT-region gate still stops:
  that is a conservative design choice (separate adjudication needed), not
  a claim about upstream branch precedence.
"""

import re
import struct

APPROVAL_STATUS = "UNAPPROVED"
FORMAL = "STOP_UNAPPROVED"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
READBACK_METHODS = {
    "firmware_pre_xnu_capture",
    "bootloader_pre_xnu_capture",
    "external_offline_capture",
}
CLEARING_EVENTS = {"xnu_next_boot_started", "xnu_boot_started", "panic_bzero"}


def _int(v):
    return type(v) is int


def _hash(v):
    return isinstance(v, str) and bool(SHA256.match(v))


def _dict(v):
    return v if isinstance(v, dict) else {}


def evaluate(bundle):
    """Return {'evidence_ok': bool, 'formal_authorization': str, 'reasons': [...]}.

    Never raises on malformed input; every defect becomes a reason.
    """
    r = []
    b = _dict(bundle)
    if b is not bundle:
        r.append("bundle_not_object")

    if b.get("synthetic") is not True:
        r.append("STOP_non_synthetic_unapproved_gate")
    if b.get("claims_formal_approval"):
        r.append("STOP_input_cannot_self_approve")

    binding = b.get("binding_id")
    if not (isinstance(binding, str) and binding):
        r.append("missing_binding_id")

    consumer = _dict(b.get("consumer"))
    region = _dict(b.get("region"))
    encoding = _dict(b.get("encoding"))
    readback = _dict(b.get("readback"))
    for name, sec in (("consumer", consumer), ("region", region),
                      ("encoding", encoding), ("readback", readback)):
        if not sec:
            r.append(f"missing_{name}")
        elif binding and sec.get("binding_id") != binding:
            r.append(f"{name}_binding_mismatch")

    # ---- consumer: node, item (3) header, item (4) PADDR -----------------
    if consumer.get("node_name") != "pram":
        r.append("node_name_not_pram")
    if consumer.get("placement_closed") is not True:
        # Report proves the literal name, not root placement semantics.
        r.append("node_placement_unclosed")

    header = _dict(consumer.get("header"))
    header_size = header.get("size_bytes")
    if header.get("status") != "CLOSED":
        r.append("HARD_STOP_item3_header_size_unclosed")
        header_size = None
    elif not (_int(header_size) and header_size > 0):
        r.append("HARD_STOP_item3_header_size_invalid")
        header_size = None
    elif not _hash(header.get("evidence_sha256")):
        r.append("HARD_STOP_item3_header_evidence_unhashed")
        header_size = None

    paddr = _dict(consumer.get("paddr"))
    if paddr.get("status") != "CLOSED" or type(paddr.get("defined_for_target")) is not bool:
        r.append("HARD_STOP_item4_paddr_unclosed")
    elif not _hash(paddr.get("evidence_sha256")):
        r.append("HARD_STOP_item4_paddr_evidence_unhashed")
    elif paddr["defined_for_target"] is True:
        r.append("HARD_STOP_item4_paddr_defined_needs_separate_adjudication")

    # ---- region: ownership / clearability / non-ramoops ------------------
    base, reg_len, chosen = (region.get("base"), region.get("reg_length"),
                             region.get("chosen_size"))
    nums_ok = all(_int(v) for v in (base, reg_len, chosen))
    if not nums_ok:
        r.append("region_numbers_missing_or_not_int")
    else:
        if base < 0 or reg_len <= 0 or chosen <= 0:
            r.append("region_nonpositive_or_negative")
            nums_ok = False
        if chosen > 0xFFFFFFFF:
            r.append("chosen_size_exceeds_uint32")
            nums_ok = False
        if base + reg_len > 1 << 64:
            r.append("region_overflows_uint64")
            nums_ok = False
        if chosen > reg_len:
            # Clearing span is [base, base+chosen); it must stay in-region.
            r.append("chosen_size_exceeds_reg_length")
        if header_size is not None and chosen < header_size:
            r.append("chosen_size_below_header_size")

    if region.get("evidence_level") != "proven_ownership":
        # "candidate" / "proposed" / undeclared all stop here, by design.
        r.append("HARD_STOP_candidate_is_not_ownership_evidence")
    if region.get("origin") != "firmware_explicit_for_xnu":
        r.append("origin_not_firmware_explicit_for_xnu")
    if region.get("reused_ramoops") is not False:
        r.append("ramoops_reuse_or_undeclared")
    if region.get("exclusive_owner") != "XNU":
        r.append("exclusive_owner_not_xnu")
    if region.get("other_owners") != []:
        r.append("other_owners_present_or_undeclared")
    for field in ("firmware_explicit", "clearable",
                  "clear_consequence_assessed", "runtime_placement_confirmed",
                  "pool_excluded", "adt_excluded"):
        if region.get(field) is not True:
            r.append(f"region_{field}_not_proven")
    if region and not _hash(region.get("evidence_sha256")):
        r.append("region_evidence_unhashed")

    # ---- encoding: four-cell trap -----------------------------------------
    # Length alone cannot distinguish XNU 2x64 from Linux 2+2 cells (both
    # 16 B). Require explicit provenance AND exact decode==evidence binding.
    if encoding.get("provenance") != "xnu_2x64le":
        r.append("encoding_provenance_not_xnu_2x64le")
    reg_bytes = chosen_bytes = None
    try:
        reg_bytes = bytes.fromhex(encoding.get("reg_hex", ""))
    except (ValueError, TypeError):
        r.append("reg_hex_invalid")
    try:
        chosen_bytes = bytes.fromhex(encoding.get("chosen_hex", ""))
    except (ValueError, TypeError):
        r.append("chosen_hex_invalid")
    if reg_bytes is not None and len(reg_bytes) != 16:
        r.append("reg_not_16_bytes")
        reg_bytes = None
    if chosen_bytes is not None and len(chosen_bytes) != 4:
        r.append("chosen_not_4_bytes")
        chosen_bytes = None
    if reg_bytes is not None and nums_ok:
        if struct.unpack("<QQ", reg_bytes) != (base, reg_len):
            r.append("reg_decode_mismatch_evidenced_interval")
    if chosen_bytes is not None and nums_ok:
        if struct.unpack("<I", chosen_bytes)[0] != chosen:
            r.append("chosen_decode_mismatch_evidenced_size")

    # ---- readback: completed before the next XNU boot clears it ----------
    if readback.get("method") not in READBACK_METHODS:
        r.append("readback_method_not_pre_xnu_or_offline")
    if readback.get("relies_on_early_exit") is not False:
        r.append("readback_relies_on_early_exit_or_undeclared")
    if readback and not _hash(readback.get("capture_sha256")):
        r.append("capture_unhashed")
    cap_base, cap_len = readback.get("capture_base"), readback.get("capture_length")
    if nums_ok:
        if not (_int(cap_base) and _int(cap_len) and cap_len > 0
                and cap_base <= base and cap_base + cap_len >= base + chosen):
            r.append("capture_does_not_cover_cleared_span")

    events = readback.get("events")
    if not (isinstance(events, list) and events
            and all(isinstance(e, dict) and _int(e.get("seq"))
                    and isinstance(e.get("type"), str) for e in events)):
        r.append("readback_events_malformed")
    else:
        seqs = [e["seq"] for e in events]
        if seqs != sorted(seqs) or len(set(seqs)) != len(seqs):
            r.append("readback_event_seq_not_strictly_increasing")
        types = [e["type"] for e in events]
        for need in ("panic_recorded", "readback_completed",
                     "xnu_next_boot_started"):
            if types.count(need) != 1:
                r.append(f"readback_event_{need}_not_exactly_once")
        if all(types.count(n) == 1 for n in ("panic_recorded",
                                             "readback_completed",
                                             "xnu_next_boot_started")):
            i_panic = types.index("panic_recorded")
            i_read = types.index("readback_completed")
            i_boot = types.index("xnu_next_boot_started")
            if not (i_panic < i_read < i_boot):
                r.append("readback_not_between_panic_and_next_xnu_boot")
            if any(t in CLEARING_EVENTS for t in types[i_panic + 1:i_read]):
                r.append("clearing_event_before_readback_completed")

    return {"evidence_ok": not r, "formal_authorization": FORMAL,
            "approval_status": APPROVAL_STATUS, "reasons": r}
