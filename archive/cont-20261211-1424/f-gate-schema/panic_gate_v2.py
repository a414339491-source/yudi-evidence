#!/usr/bin/env python3
"""UNAPPROVED offline DRAFT: panic readback gate v2 (synthetic only).

NOT in use, does not replace f-panic-gate/panic_gate.py (v1), which is
untouched. Written 2026-12-11 to close the two gaps pinned by
b-panic-pool/DESIGN.txt section 3, for separate review only:

Gap 1 (origin): v1 accepts only firmware_explicit_for_xnu, so a
launcher-owned reservation would be refused even with complete evidence.
v2 accepts both origins verbatim; relabelling is still impossible because
the origin must equal the origin inside the recomputed carve handoff.

Gap 2 (self-declared booleans): v1 pool_excluded / adt_excluded (and
firmware_explicit / clearable / clear_consequence_assessed) were booleans
with no source binding. A hash of a self-presented handoff record would
NOT fix that -- anyone can forge a record and hash it correctly; a hash
proves integrity, not provenance, and no trusted registry/signature path
exists here. So v2 takes the full pool-carve bundle, re-runs the
hash-pinned pool_carve_gate.py itself, derives the handoff, and only then
checks the presented handoff_sha256 against the derived record. The five
legacy booleans are removed from the schema and refused if present:
pool exclusion, clearability+consequence, ADT same-publication and the
exclusivity route (used-payload U / exclusion-list X) are all derived
from the carve gate's evidence packet. Note v1 "adt_excluded" conflated
two things; route U is not an ADT exclusion list, so v2 does not demand
an exclusion claim on route U.

Unchanged from v1: synthetic-only, formal always STOP_UNAPPROVED, items
(3)/(4) hard stops with no defaults (the 188+U narrowing is NOT encoded:
188 rests on an unproven macro-size assumption and U is unknown, so
neither 188 nor any bound from it belongs in a gate), candidate is never
evidence, ramoops reuse refused under any label, four-cell trap, pre-clear
readback timing, no early-exit reliance. Present-day shape still hard-stops.
No yudi interval, header size, or PADDR value appears in this file.
"""
import hashlib
import importlib.util
import json
import re
import struct
from pathlib import Path

APPROVAL_STATUS = "UNAPPROVED_DRAFT_NOT_IN_USE"
FORMAL = "STOP_UNAPPROVED"
GATE_VERSION = 2
SHA256 = re.compile(r"^[0-9a-f]{64}$")
READBACK_METHODS = {"firmware_pre_xnu_capture",
                    "bootloader_pre_xnu_capture", "external_offline_capture"}
CLEARING_EVENTS = {"xnu_next_boot_started", "xnu_boot_started", "panic_bzero"}
ORIGINS = {"firmware_explicit_for_xnu", "launcher_owned_explicit_for_xnu"}
LEGACY_BOOLEANS = ("firmware_explicit", "pool_excluded", "adt_excluded",
                   "clearable", "clear_consequence_assessed")
POOL_GATE = Path(__file__).parent.parent / "b-panic-pool" / "pool_carve_gate.py"
POOL_GATE_SHA256 = ("a2e2812690f94cde72af6cf166e51dca1ac812b02318b70da"
                    "5977194c9c36b86")


def _int(v):
    return type(v) is int


def _hash(v):
    return isinstance(v, str) and bool(SHA256.match(v))


def _dict(v):
    return v if isinstance(v, dict) else {}


def handoff_sha256(handoff):
    """Canonical digest of a carve handoff record (integrity only)."""
    return hashlib.sha256(json.dumps(
        handoff, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _load_pool_gate():
    """Return the pinned pool gate module, or None if the file drifted."""
    try:
        if hashlib.sha256(POOL_GATE.read_bytes()).hexdigest() != POOL_GATE_SHA256:
            return None
        spec = importlib.util.spec_from_file_location("pinned_pool_gate",
                                                      POOL_GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def evaluate(bundle):
    """{'evidence_ok', 'formal_authorization', 'reasons', 'derived'}.

    Never raises on malformed input. 'derived' (origin/route/handoff hash)
    is present only when the carve bundle itself passed the pinned gate.
    """
    r, derived = [], None
    b = _dict(bundle)
    if b is not bundle:
        r.append("bundle_not_object")
    if b.get("synthetic") is not True:
        r.append("STOP_non_synthetic_unapproved_gate")
    if b.get("claims_formal_approval"):
        r.append("STOP_input_cannot_self_approve")
    if b.get("gate_version") != GATE_VERSION:
        r.append("gate_version_not_2_no_silent_upgrade")
    binding = b.get("binding_id")
    if not (isinstance(binding, str) and binding):
        r.append("missing_binding_id")
        binding = None
    secs = {}
    for name in ("consumer", "region", "encoding", "readback"):
        secs[name] = _dict(b.get(name))
        if not secs[name]:
            r.append(f"missing_{name}")
        elif binding and secs[name].get("binding_id") != binding:
            r.append(f"{name}_binding_mismatch")
    consumer, region = secs["consumer"], secs["region"]
    encoding, readback = secs["encoding"], secs["readback"]

    # ---- consumer: (3)/(4) hard stops, identical to v1 -------------------
    if consumer.get("node_name") != "pram":
        r.append("node_name_not_pram")
    if consumer.get("placement_closed") is not True:
        r.append("node_placement_unclosed")
    header = _dict(consumer.get("header"))
    header_size = header.get("size_bytes")
    if header.get("status") != "CLOSED":
        r.append("HARD_STOP_item3_header_size_unclosed"); header_size = None
    elif not (_int(header_size) and header_size > 0):
        r.append("HARD_STOP_item3_header_size_invalid"); header_size = None
    elif not _hash(header.get("evidence_sha256")):
        r.append("HARD_STOP_item3_header_evidence_unhashed"); header_size = None
    paddr = _dict(consumer.get("paddr"))
    if (paddr.get("status") != "CLOSED"
            or type(paddr.get("defined_for_target")) is not bool):
        r.append("HARD_STOP_item4_paddr_unclosed")
    elif not _hash(paddr.get("evidence_sha256")):
        r.append("HARD_STOP_item4_paddr_evidence_unhashed")
    elif paddr["defined_for_target"] is True:
        r.append("HARD_STOP_item4_paddr_defined_needs_separate_adjudication")

    # ---- region declarations (legacy booleans removed) -------------------
    for f in LEGACY_BOOLEANS:
        if f in region:
            r.append(f"legacy_boolean_removed_in_v2_{f}")
    base, reg_len, chosen = (region.get("base"), region.get("reg_length"),
                             region.get("chosen_size"))
    nums_ok = all(_int(v) for v in (base, reg_len, chosen))
    if not nums_ok:
        r.append("region_numbers_missing_or_not_int")
    else:
        if base < 0 or reg_len <= 0 or chosen <= 0:
            r.append("region_nonpositive_or_negative"); nums_ok = False
        if chosen > 0xFFFFFFFF:
            r.append("chosen_size_exceeds_uint32"); nums_ok = False
        if base + reg_len > 1 << 64:
            r.append("region_overflows_uint64"); nums_ok = False
        if chosen > reg_len:
            r.append("chosen_size_exceeds_reg_length")
        if header_size is not None and chosen < header_size:
            r.append("chosen_size_below_header_size")
    if region.get("evidence_level") != "proven_ownership":
        r.append("HARD_STOP_candidate_is_not_ownership_evidence")
    if region.get("origin") not in ORIGINS:
        r.append("origin_not_explicit_for_xnu")
    if region.get("reused_ramoops") is not False:
        r.append("ramoops_reuse_or_undeclared")
    if region.get("exclusive_owner") != "XNU":
        r.append("exclusive_owner_not_xnu")
    if region.get("other_owners") != []:
        r.append("other_owners_present_or_undeclared")
    if region.get("runtime_placement_confirmed") is not True:
        # Still a declaration, tied to region.evidence_sha256; the carve
        # packet proves pool bounds/ownership, not runtime placement.
        r.append("region_runtime_placement_not_proven")
    if region and not _hash(region.get("evidence_sha256")):
        r.append("region_evidence_unhashed")

    # ---- gap 2: recompute the carve, never trust a presented record -----
    pool_bundle = b.get("pool_carve_bundle")
    gate = _load_pool_gate()
    if gate is None:
        r.append("STOP_pinned_pool_gate_unavailable_or_drifted")
    elif not isinstance(pool_bundle, dict):
        r.append("missing_pool_carve_bundle_booleans_cannot_substitute")
    else:
        carve = gate.evaluate(pool_bundle)
        if not carve["ok"]:
            r.append("pool_carve_gate_refused:" + ",".join(carve["reasons"]))
        else:
            h = carve["handoff"]
            derived = {"origin": h["origin"], "pool_kind": h["pool_kind"],
                       "exclusivity_route": h["exclusivity_route"],
                       "handoff_sha256": handoff_sha256(h),
                       "evidence_bundle_sha256": h["evidence_bundle_sha256"]}
            if b.get("handoff_sha256") != derived["handoff_sha256"]:
                r.append("handoff_sha256_not_the_derived_record")
            if binding and h["binding_id"] != binding:
                r.append("carve_binding_mismatch")
            if region.get("origin") != h["origin"]:
                r.append("origin_differs_from_carve_no_relabelling")
            if nums_ok and (h["hole"] != {"base": base, "length": reg_len}
                            or h["chosen_size"] != chosen):
                r.append("region_differs_from_carved_hole")
            # Same consumer facts in both gates: a carve closed against a
            # different header/PADDR/placement must not lend this bundle
            # its handoff.
            pc = _dict(pool_bundle.get("consumer"))
            if {k: pc.get(k) for k in ("node_name", "placement_closed",
                                       "header", "paddr")} != \
               {k: consumer.get(k) for k in ("node_name", "placement_closed",
                                              "header", "paddr")}:
                r.append("consumer_differs_between_carve_and_readback_gate")

    # ---- encoding: four-cell trap, identical to v1 -----------------------
    if encoding.get("provenance") != "xnu_2x64le":
        r.append("encoding_provenance_not_xnu_2x64le")
    for key, want, fmt, expect in (
            ("reg_hex", 16, "<QQ", (base, reg_len)),
            ("chosen_hex", 4, "<I", (chosen,))):
        try:
            raw = bytes.fromhex(encoding.get(key, ""))
        except (ValueError, TypeError):
            r.append(f"{key}_invalid"); continue
        if len(raw) != want:
            r.append(f"{key}_not_{want}_bytes")
        elif nums_ok and struct.unpack(fmt, raw) != expect:
            r.append(f"{key}_decode_mismatch_evidenced_values")

    # ---- readback timing, identical to v1 --------------------------------
    if readback.get("method") not in READBACK_METHODS:
        r.append("readback_method_not_pre_xnu_or_offline")
    if readback.get("relies_on_early_exit") is not False:
        r.append("readback_relies_on_early_exit_or_undeclared")
    if readback and not _hash(readback.get("capture_sha256")):
        r.append("capture_unhashed")
    cap_base, cap_len = readback.get("capture_base"), readback.get("capture_length")
    if nums_ok and not (_int(cap_base) and _int(cap_len) and cap_len > 0
                        and cap_base <= base
                        and cap_base + cap_len >= base + chosen):
        r.append("capture_does_not_cover_cleared_span")
    events = readback.get("events")
    if not (isinstance(events, list) and events and all(
            isinstance(e, dict) and _int(e.get("seq"))
            and isinstance(e.get("type"), str) for e in events)):
        r.append("readback_events_malformed")
    else:
        seqs, types = [e["seq"] for e in events], [e["type"] for e in events]
        if seqs != sorted(seqs) or len(set(seqs)) != len(seqs):
            r.append("readback_event_seq_not_strictly_increasing")
        need = ("panic_recorded", "readback_completed", "xnu_next_boot_started")
        for n in need:
            if types.count(n) != 1:
                r.append(f"readback_event_{n}_not_exactly_once")
        if all(types.count(n) == 1 for n in need):
            i, j, k = (types.index(n) for n in need)
            if not i < j < k:
                r.append("readback_not_between_panic_and_next_xnu_boot")
            if any(t in CLEARING_EVENTS for t in types[i + 1:j]):
                r.append("clearing_event_before_readback_completed")

    return {"evidence_ok": not r, "formal_authorization": FORMAL,
            "approval_status": APPROVAL_STATUS, "gate_version": GATE_VERSION,
            "reasons": r, "derived": derived}
