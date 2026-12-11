#!/usr/bin/env python3
"""Synthetic tests only. All addresses/sizes/hashes are fixtures, not yudi
values. Integration imports the f-panic-gate readback gate read-only."""
import copy
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[2] /
                       "cont-20261211-1419" / "f-panic-gate"))
import pool_carve_gate as g
import panic_gate

H = "ab" * 32
B = "synthetic-binding-1"
POOL_B, POOL_N = 1 << 24, 1 << 22          # fixture pool
HOLE_B, HOLE_N = POOL_B + (1 << 20), 1 << 20
CHOSEN, HEADER = 1 << 18, 4096             # fixture sizes


def good(origin="firmware_explicit_for_xnu", kind="inherited_uefi_pool",
         route="exclusion_list_consumed"):
    ev = {"binding_id": B}
    for n in g.COMMON_EVIDENCE + (g.ROUTE_EVIDENCE[route],):
        ev[n] = {"level": "proven", "sha256": H, "binding_id": B}
    prot = {"binding_id": B, **{n: [] for n in g.PROTECTED_NAMES}}
    prot["ramoops"] = [{"base": POOL_B, "length": 1 << 19}]       # disjoint
    prot["kernel_payload"] = [{"base": HOLE_B + HOLE_N, "length": 1 << 19}]
    return {
        "synthetic": True, "binding_id": B,
        "alignment_bytes": 1 << 12, "min_pool_remainder_bytes": 1 << 20,
        "pool": {"binding_id": B, "pool_kind": kind,
                 "base": POOL_B, "length": POOL_N},
        "hole": {"binding_id": B, "base": HOLE_B, "length": HOLE_N,
                 "chosen_size": CHOSEN, "origin": origin,
                 "reused_ramoops": False, "exclusive_owner": "XNU",
                 "other_owners": [], "exclusivity_route": route},
        "protected": prot,
        "consumer": {"binding_id": B, "node_name": "pram",
                     "placement_closed": True,
                     "header": {"status": "CLOSED", "size_bytes": HEADER,
                                "evidence_sha256": H},
                     "paddr": {"status": "CLOSED",
                               "defined_for_target": False,
                               "evidence_sha256": H}},
        "evidence": ev,
    }


def f_bundle(handoff):
    """Assemble an f-panic-gate bundle from a carve handoff, verbatim."""
    hb, hn = handoff["hole"]["base"], handoff["hole"]["length"]
    return {
        "synthetic": True, "binding_id": B,
        "consumer": {"binding_id": B, "node_name": "pram",
                     "placement_closed": True,
                     "header": {"status": "CLOSED", "size_bytes": HEADER,
                                "evidence_sha256": H},
                     "paddr": {"status": "CLOSED",
                               "defined_for_target": False,
                               "evidence_sha256": H}},
        "region": {"binding_id": B, "base": hb, "reg_length": hn,
                   "chosen_size": handoff["chosen_size"],
                   "evidence_level": "proven_ownership",
                   "origin": handoff["origin"], "reused_ramoops": False,
                   "exclusive_owner": "XNU", "other_owners": [],
                   "firmware_explicit": True, "clearable": True,
                   "clear_consequence_assessed": True,
                   "runtime_placement_confirmed": True,
                   "pool_excluded": handoff["pool_excluded"],
                   "adt_excluded": True, "evidence_sha256": H},
        "encoding": {"binding_id": B, "provenance": "xnu_2x64le",
                     "reg_hex": struct.pack("<QQ", hb, hn).hex(),
                     "chosen_hex": struct.pack("<I", CHOSEN).hex()},
        "readback": {"binding_id": B,
                     "method": "bootloader_pre_xnu_capture",
                     "relies_on_early_exit": False, "capture_sha256": H,
                     "capture_base": hb, "capture_length": CHOSEN,
                     "events": [{"seq": 1, "type": "panic_recorded"},
                                {"seq": 2, "type": "readback_completed"},
                                {"seq": 3, "type": "xnu_next_boot_started"}]},
    }


cases = []
def case(name, fn):
    cases.append((name, fn))

def mut(fn, base=None):
    b = copy.deepcopy(base if base is not None else good())
    fn(b)
    return g.evaluate(b)

def rejected(res, needle=None):
    return (not res["ok"] and res["handoff"] is None
            and res["formal_authorization"] == "STOP_UNAPPROVED"
            and (needle is None or any(needle in x for x in res["reasons"])))

# positives
case("01 good firmware/exclusion-route ok, remainders exact",
     lambda: (lambda x: x["ok"] and x["handoff"]["remainders"] == [
         {"base": POOL_B, "length": HOLE_B - POOL_B},
         {"base": HOLE_B + HOLE_N, "length": POOL_B + POOL_N - HOLE_B - HOLE_N}]
         and x["handoff"]["cleared_span"] == {"base": HOLE_B, "length": CHOSEN}
         and x["formal_authorization"] == "STOP_UNAPPROVED")(g.evaluate(good())))
case("02 good launcher/used-payload route ok",
     lambda: g.evaluate(good("launcher_owned_explicit_for_xnu",
                             "launcher_owned_usable",
                             "used_payload_not_released"))["ok"])
case("03 hole at pool start ok (touching protected ok)",
     lambda: mut(lambda b: (b["hole"].update(base=POOL_B),
                            b["protected"].update(ramoops=[]),
                            b["protected"].update(kernel_payload=[
                                {"base": POOL_B + HOLE_N, "length": 4096}])))["ok"])
case("04 hole at pool end ok",
     lambda: mut(lambda b: (b["hole"].update(base=POOL_B + POOL_N - HOLE_N),
                            b["protected"].update(kernel_payload=[])))["ok"])

# geometry negatives
case("05 overlap ramoops refused",
     lambda: rejected(mut(lambda b: b["protected"].update(ramoops=[
         {"base": HOLE_B - 4096, "length": 8192}])), "hole_overlaps_ramoops"))
case("06 overlap video_shared_pool refused",
     lambda: rejected(mut(lambda b: b["protected"].update(video_shared_pool=[
         {"base": HOLE_B + 4096, "length": 4096}])), "video_shared_pool"))
case("07 overlap dynamic_pools refused",
     lambda: rejected(mut(lambda b: b["protected"].update(dynamic_pools=[
         {"base": HOLE_B, "length": 4096}])), "dynamic_pools"))
case("08 past pool end refused",
     lambda: rejected(mut(lambda b: b["hole"].update(
         base=POOL_B + POOL_N - HOLE_N + 4096)), "hole_outside_pool"))
case("09 hole before pool refused",
     lambda: rejected(mut(lambda b: b["hole"].update(base=POOL_B - HOLE_N)),
                      "hole_outside_pool"))
case("10 unaligned hole base refused",
     lambda: rejected(mut(lambda b: b["hole"].update(base=HOLE_B + 1)),
                      "unaligned"))
case("11 unaligned hole length refused",
     lambda: rejected(mut(lambda b: b["hole"].update(length=HOLE_N + 4095)),
                      "unaligned"))
case("12 alignment missing refused (no default)",
     lambda: rejected(mut(lambda b: b.pop("alignment_bytes")), "alignment"))
case("13 alignment not power of two refused",
     lambda: rejected(mut(lambda b: b.update(alignment_bytes=3000)),
                      "alignment"))
case("14 hole consumes entire pool refused",
     lambda: rejected(mut(lambda b: (b["hole"].update(base=POOL_B,
                                                      length=POOL_N),
                                     b["protected"].update(ramoops=[],
                                                           kernel_payload=[]))),
                      "entire_pool"))
case("15 remainder below minimum refused",
     lambda: rejected(mut(lambda b: b.update(
         min_pool_remainder_bytes=POOL_N)), "below_minimum"))
case("16 min remainder missing refused (no default)",
     lambda: rejected(mut(lambda b: b.pop("min_pool_remainder_bytes")),
                      "min_pool_remainder"))
case("17 chosen exceeds hole refused",
     lambda: rejected(mut(lambda b: b["hole"].update(chosen_size=HOLE_N + 1)),
                      "chosen_size_exceeds_hole"))
case("18 chosen below header refused",
     lambda: rejected(mut(lambda b: b["hole"].update(chosen_size=HEADER - 1)),
                      "below_header"))
case("19 uint64 overflow refused",
     lambda: rejected(mut(lambda b: b["pool"].update(base=(1 << 64) - 4096)),
                      "pool_interval_invalid"))
case("20 zero hole base refused",
     lambda: rejected(mut(lambda b: (b["pool"].update(base=0),
                                     b["hole"].update(base=0))), "zero"))
case("21 bool as int refused",
     lambda: rejected(mut(lambda b: b["hole"].update(length=True)),
                      "hole_interval_invalid"))
case("22 protected name missing refused",
     lambda: rejected(mut(lambda b: b["protected"].pop("dynamic_pools")),
                      "protected_missing_dynamic_pools"))
case("23 protected interval malformed refused",
     lambda: rejected(mut(lambda b: b["protected"].update(
         firmware_fd=[{"base": -1, "length": 4096}])), "firmware_fd"))

# evidence / ownership negatives
for i, name in enumerate(g.COMMON_EVIDENCE):
    case(f"{24+i:02d} evidence missing {name} refused",
         lambda n=name: rejected(mut(lambda b: b["evidence"].pop(n)),
                                 f"evidence_missing_{n}"))
case("32 route evidence missing refused",
     lambda: rejected(mut(lambda b: b["evidence"].pop(
         "exclusion_list_consumed_by_same_kernel")), "evidence_missing"))
case("33 candidate posing as proven refused (all else perfect)",
     lambda: rejected(mut(lambda b: b["evidence"]["hole_ownership"].update(
         level="candidate")), "HARD_STOP_candidate_is_not_evidence"))
case("34 undeclared level refused",
     lambda: rejected(mut(lambda b: b["evidence"]["lifecycle"].pop("level")),
                      "candidate_is_not_evidence"))
case("35 evidence unhashed refused",
     lambda: rejected(mut(lambda b: b["evidence"]["pool_bounds"].update(
         sha256="x")), "unhashed"))
case("36 evidence binding mismatch refused",
     lambda: rejected(mut(lambda b: b["evidence"]["pool_bounds"].update(
         binding_id="other")), "binding_mismatch"))
case("37 ramoops reuse refused",
     lambda: rejected(mut(lambda b: b["hole"].update(reused_ramoops=True)),
                      "ramoops"))
case("38 ramoops relabelled launcher still refused",
     lambda: rejected(mut(lambda b: b["hole"].update(reused_ramoops=True),
                          good("launcher_owned_explicit_for_xnu",
                               "launcher_owned_usable")), "ramoops"))
case("39 launcher origin with inherited pool refused",
     lambda: rejected(g.evaluate(good("launcher_owned_explicit_for_xnu",
                                      "inherited_uefi_pool")),
                      "launcher_origin_with_inherited_pool"))
case("40 'adt_address_written' is not an exclusivity route",
     lambda: rejected(mut(lambda b: b["hole"].update(
         exclusivity_route="adt_address_written")), "exclusivity_route"))
case("41 other owner present refused",
     lambda: rejected(mut(lambda b: b["hole"].update(
         other_owners=["UEFI"])), "other_owners"))
case("42 item3 unclosed hard stop",
     lambda: rejected(mut(lambda b: b["consumer"]["header"].update(
         status="MISSING")), "item3"))
case("43 item3 guessed hard stop",
     lambda: rejected(mut(lambda b: b["consumer"]["header"].update(
         status="GUESSED")), "item3"))
case("44 item4 unclosed hard stop",
     lambda: rejected(mut(lambda b: b["consumer"]["paddr"].update(
         status="MISSING")), "item4"))
case("45 item4 defined stops for adjudication",
     lambda: rejected(mut(lambda b: b["consumer"]["paddr"].update(
         defined_for_target=True)), "separate_adjudication"))
case("46 placement unclosed refused",
     lambda: rejected(mut(lambda b: b["consumer"].update(
         placement_closed=False)), "placement"))
case("47 present-day shape hard stops (3/4 open, candidate, no evidence)",
     lambda: rejected(g.evaluate({
         "synthetic": True, "binding_id": B,
         "pool": {"binding_id": B}, "hole": {"binding_id": B,
                  "origin": "candidate"},
         "protected": {"binding_id": B},
         "consumer": {"binding_id": B, "node_name": "pram"},
         "evidence": {"binding_id": B}}), "item3"))
case("48 non-synthetic refused, no remainders produced",
     lambda: rejected(mut(lambda b: b.update(synthetic=False)),
                      "non_synthetic"))
case("49 self-approval refused",
     lambda: rejected(mut(lambda b: b.update(claims_formal_approval=True)),
                      "self_approve"))
case("50 malformed input does not raise",
     lambda: rejected(g.evaluate(None)) and rejected(g.evaluate([1, 2])))

# integration with f-panic-gate
def integ_firmware():
    x = g.evaluate(good())
    f = panic_gate.evaluate(f_bundle(x["handoff"]))
    return x["ok"] and f["evidence_ok"] and \
        f["formal_authorization"] == "STOP_UNAPPROVED"
case("51 integration: firmware route passes f gate, still formal STOP",
     integ_firmware)

def integ_launcher_gap():
    x = g.evaluate(good("launcher_owned_explicit_for_xnu",
                        "launcher_owned_usable"))
    f = panic_gate.evaluate(f_bundle(x["handoff"]))
    # Known gap: f gate v1 accepts only firmware origin. Origin must be
    # passed verbatim and refused, never relabelled to slip through.
    return (x["ok"]
            and x["handoff"]["origin"] == "launcher_owned_explicit_for_xnu"
            and not f["evidence_ok"]
            and "origin_not_firmware_explicit_for_xnu" in f["reasons"])
case("52 integration: launcher origin verbatim, f gate v1 refuses (gap)",
     integ_launcher_gap)

def integ_refused_no_handoff():
    x = mut(lambda b: b["evidence"].pop("lifecycle"))
    return not x["ok"] and x["handoff"] is None
case("53 integration: refused carve yields no handoff for f gate",
     integ_refused_no_handoff)

def main():
    passed, first = 0, None
    for name, fn in cases:
        try:
            ok = bool(fn())
        except Exception as e:  # noqa: BLE001
            ok, name = False, f"{name} EXC {type(e).__name__}: {e}"
        print(f"{'PASS' if ok else 'FAIL'} {name}")
        passed += ok
        if not ok and first is None:
            first = name
    print(f"ran={len(cases)} passed={passed} first_error={first or 'none'}")
    return 0 if passed == len(cases) else 1

if __name__ == "__main__":
    sys.exit(main())
