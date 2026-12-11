#!/usr/bin/env python3
"""UNAPPROVED, offline, synthetic-only pool-carving / ownership gate.

Self-written 2026-12-11 (yudi line B) from in-case reports only; see
DESIGN.txt in this directory. Contains no yudi address, pool bound,
alignment, header size, or PLATFORM_PANIC_LOG_PADDR value. Non-synthetic
bundles are refused and produce no remainder intervals; formal
authorization is always STOP_UNAPPROVED. A candidate is never evidence:
any evidence item not explicitly level="proven" hard-stops the bundle.
"""
import hashlib
import json
import re

FORMAL = "STOP_UNAPPROVED"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
U64 = 1 << 64

PROTECTED_NAMES = (
    "ramoops", "firmware_fd", "firmware_stack", "factory_reserved",
    "kernel_payload", "framebuffer", "video_shared_pool",
    "ordinary_allocatable_elsewhere", "dynamic_pools",
)
COMMON_EVIDENCE = (
    "pool_bounds", "pool_ownership", "hole_ownership",
    "clearable_and_consequence", "lifecycle", "adt_same_publication",
    "exit_failure_path", "protected_inventory_complete",
)
ROUTE_EVIDENCE = {
    "used_payload_not_released": "in_used_payload_not_released",
    "exclusion_list_consumed": "exclusion_list_consumed_by_same_kernel",
}
ORIGINS = {"firmware_explicit_for_xnu", "launcher_owned_explicit_for_xnu"}
POOL_KINDS = {"inherited_uefi_pool", "launcher_owned_usable"}


def _int(v):
    return type(v) is int


def _hash(v):
    return isinstance(v, str) and bool(SHA256.match(v))


def _dict(v):
    return v if isinstance(v, dict) else {}


def _interval(sec):
    """(base, length) if well-formed half-open interval, else None."""
    b, n = sec.get("base"), sec.get("length")
    if not (_int(b) and _int(n) and b >= 0 and n > 0 and b + n <= U64):
        return None
    return b, n


def evaluate(bundle):
    """Return dict(ok, formal_authorization, reasons, handoff|None).

    Never raises on malformed input; every defect becomes a reason.
    Handoff (with synthetic remainders) is produced only when ok.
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
        binding = None
    secs = {}
    for name in ("pool", "hole", "protected", "consumer", "evidence"):
        sec = _dict(b.get(name))
        secs[name] = sec
        if not sec:
            r.append(f"missing_{name}")
        elif binding and sec.get("binding_id") != binding:
            r.append(f"{name}_binding_mismatch")
    pool, hole, prot, cons, ev = (secs[k] for k in
                                  ("pool", "hole", "protected",
                                   "consumer", "evidence"))

    # ---- consumer: items (3)/(4) hard stops, no defaults ----------------
    if cons.get("node_name") != "pram":
        r.append("node_name_not_pram")
    if cons.get("placement_closed") is not True:
        r.append("node_placement_unclosed")
    header = _dict(cons.get("header"))
    header_size = header.get("size_bytes")
    if header.get("status") != "CLOSED":
        r.append("HARD_STOP_item3_header_size_unclosed"); header_size = None
    elif not (_int(header_size) and header_size > 0):
        r.append("HARD_STOP_item3_header_size_invalid"); header_size = None
    elif not _hash(header.get("evidence_sha256")):
        r.append("HARD_STOP_item3_header_evidence_unhashed"); header_size = None
    paddr = _dict(cons.get("paddr"))
    if paddr.get("status") != "CLOSED" or type(paddr.get("defined_for_target")) is not bool:
        r.append("HARD_STOP_item4_paddr_unclosed")
    elif not _hash(paddr.get("evidence_sha256")):
        r.append("HARD_STOP_item4_paddr_evidence_unhashed")
    elif paddr["defined_for_target"] is True:
        r.append("HARD_STOP_item4_paddr_defined_needs_separate_adjudication")

    # ---- ownership declarations ------------------------------------------
    origin = hole.get("origin")
    if origin not in ORIGINS:
        r.append("origin_not_explicit_for_xnu")
    if hole.get("reused_ramoops") is not False:
        r.append("ramoops_reuse_or_undeclared")
    if hole.get("exclusive_owner") != "XNU":
        r.append("exclusive_owner_not_xnu")
    if hole.get("other_owners") != []:
        r.append("other_owners_present_or_undeclared")
    kind = pool.get("pool_kind")
    if kind not in POOL_KINDS:
        r.append("pool_kind_undeclared")
    elif origin == "launcher_owned_explicit_for_xnu" and kind != "launcher_owned_usable":
        # Inherited UEFI pool bounds must not pose as launcher-owned memory.
        r.append("launcher_origin_with_inherited_pool")
    route = hole.get("exclusivity_route")
    if route not in ROUTE_EVIDENCE:
        # "ADT address written" / "below TopOfKernelData" are not routes.
        r.append("exclusivity_route_missing_or_invalid")

    # ---- evidence packet: missing one = refuse; candidate != proven -----
    needed = list(COMMON_EVIDENCE)
    if route in ROUTE_EVIDENCE:
        needed.append(ROUTE_EVIDENCE[route])
    for name in needed:
        item = _dict(ev.get(name))
        if not item:
            r.append(f"evidence_missing_{name}")
            continue
        if item.get("level") != "proven":
            r.append(f"HARD_STOP_candidate_is_not_evidence_{name}")
        if not _hash(item.get("sha256")):
            r.append(f"evidence_unhashed_{name}")
        if binding and item.get("binding_id") != binding:
            r.append(f"evidence_binding_mismatch_{name}")

    # ---- geometry ---------------------------------------------------------
    p, h = _interval(pool), _interval(hole)
    if p is None:
        r.append("pool_interval_invalid")
    if h is None:
        r.append("hole_interval_invalid")
    align = b.get("alignment_bytes")
    if not (_int(align) and align > 0 and align & (align - 1) == 0):
        r.append("alignment_missing_or_not_power_of_two"); align = None
    min_rem = b.get("min_pool_remainder_bytes")
    if not (_int(min_rem) and min_rem > 0):
        r.append("min_pool_remainder_missing_or_invalid"); min_rem = None
    chosen = hole.get("chosen_size")
    if not (_int(chosen) and 0 < chosen <= 0xFFFFFFFF):
        r.append("chosen_size_invalid"); chosen = None

    remainders = None
    if p and h:
        (pb, pn), (hb, hn) = p, h
        if hb == 0:
            r.append("hole_base_zero")
        if align and any(v % align for v in (pb, pn, hb, hn)):
            r.append("pool_or_hole_unaligned")
        if not (pb <= hb and hb + hn <= pb + pn):
            r.append("hole_outside_pool")
        elif hn == pn:
            r.append("hole_consumes_entire_pool")
        else:
            remainders = [(s, e - s) for s, e in
                          ((pb, hb), (hb + hn, pb + pn)) if e > s]
            if min_rem and sum(n for _, n in remainders) < min_rem:
                r.append("pool_remainder_below_minimum")
        if chosen is not None:
            if chosen > hn:
                r.append("chosen_size_exceeds_hole")
            if header_size is not None and chosen < header_size:
                r.append("chosen_size_below_header_size")
        # protected: every name explicit, true overlap refused, touch ok
        for name in PROTECTED_NAMES:
            lst = prot.get(name)
            if not isinstance(lst, list):
                r.append(f"protected_missing_{name}")
                continue
            for entry in lst:
                iv = _interval(_dict(entry))
                if iv is None:
                    r.append(f"protected_interval_invalid_{name}")
                elif iv[0] < hb + hn and hb < iv[0] + iv[1]:
                    r.append(f"hole_overlaps_{name}")

    ok = not r
    handoff = None
    if ok:
        (pb, pn), (hb, hn) = p, h
        digest = hashlib.sha256(json.dumps(
            b, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        handoff = {
            "synthetic": True,
            "label": "SYNTHETIC_NOT_A_DEVICE_VALUE",
            "binding_id": binding,
            "origin": origin,  # passed through verbatim, never relabelled
            "pool_kind": kind,
            "exclusivity_route": route,
            "hole": {"base": hb, "length": hn},
            "chosen_size": chosen,
            "cleared_span": {"base": hb, "length": chosen},
            "pool_excluded": True,
            "remainders": [{"base": s, "length": n} for s, n in remainders],
            "evidence_bundle_sha256": digest,
            "formal_authorization": FORMAL,
        }
    return {"ok": ok, "formal_authorization": FORMAL,
            "approval_status": "UNAPPROVED", "reasons": r,
            "handoff": handoff}
