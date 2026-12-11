#!/usr/bin/env python3
"""Synthetic-only tests. Every address/size/hash below is an invented test
fixture, NOT a yudi interval, header size, or PADDR value."""
import copy
import struct
import unittest

from panic_gate import evaluate

B = "SYNTHETIC-BINDING-1"
BASE, REG, CHOSEN, HDR = 0x10000000, 0x10000, 0x8000, 64  # fixtures only


def good():
    return {
        "synthetic": True, "binding_id": B,
        "consumer": {"binding_id": B, "node_name": "pram",
                     "placement_closed": True,
                     "header": {"status": "CLOSED", "size_bytes": HDR,
                                "evidence_sha256": "a" * 64},
                     "paddr": {"status": "CLOSED",
                               "defined_for_target": False,
                               "evidence_sha256": "b" * 64}},
        "region": {"binding_id": B, "base": BASE, "reg_length": REG,
                   "chosen_size": CHOSEN,
                   "evidence_level": "proven_ownership",
                   "origin": "firmware_explicit_for_xnu",
                   "reused_ramoops": False, "exclusive_owner": "XNU",
                   "other_owners": [], "firmware_explicit": True,
                   "clearable": True, "clear_consequence_assessed": True,
                   "runtime_placement_confirmed": True,
                   "pool_excluded": True, "adt_excluded": True,
                   "evidence_sha256": "c" * 64},
        "encoding": {"binding_id": B, "provenance": "xnu_2x64le",
                     "reg_hex": struct.pack("<QQ", BASE, REG).hex(),
                     "chosen_hex": struct.pack("<I", CHOSEN).hex()},
        "readback": {"binding_id": B,
                     "method": "firmware_pre_xnu_capture",
                     "relies_on_early_exit": False,
                     "capture_base": BASE, "capture_length": CHOSEN,
                     "capture_sha256": "d" * 64,
                     "events": [{"seq": 1, "type": "panic_recorded"},
                                {"seq": 2, "type": "readback_completed"},
                                {"seq": 3, "type": "xnu_next_boot_started"}]},
    }


def mut(fn):
    b = copy.deepcopy(good()); fn(b); return evaluate(b)


class Gate(unittest.TestCase):
    def assertStop(self, res, needle=None):
        self.assertFalse(res["evidence_ok"], res)
        self.assertEqual(res["formal_authorization"], "STOP_UNAPPROVED")
        if needle:
            self.assertTrue(any(needle in x for x in res["reasons"]), res)

    def test_01_good_synthetic_evidence_ok(self):
        res = evaluate(good()); self.assertTrue(res["evidence_ok"], res)

    def test_02_good_still_formally_stopped(self):
        self.assertEqual(evaluate(good())["formal_authorization"],
                         "STOP_UNAPPROVED")

    def test_03_current_state_hard_stop(self):
        # Reports: qualified intervals 0, items (3)(4) unclosed, placement
        # caveat, no readback. No values invented to fill the gaps.
        res = evaluate({"synthetic": True, "binding_id": B,
                        "consumer": {"binding_id": B, "node_name": "pram",
                                     "placement_closed": False,
                                     "header": {"status": "UNCLOSED"},
                                     "paddr": {"status": "UNCLOSED"}}})
        self.assertStop(res, "HARD_STOP_item3")
        self.assertTrue(any("HARD_STOP_item4" in x for x in res["reasons"]))
        self.assertTrue(any("missing_region" in x for x in res["reasons"]))

    def test_04_candidate_is_not_ownership(self):
        # Even a bundle perfect in every other field stops at "candidate".
        self.assertStop(mut(lambda b: b["region"].update(
            evidence_level="candidate")), "candidate_is_not_ownership")

    def test_05_evidence_level_undeclared(self):
        self.assertStop(mut(lambda b: b["region"].pop("evidence_level")),
                        "candidate_is_not_ownership")

    def test_06_missing_header(self):
        self.assertStop(mut(lambda b: b["consumer"].update(header={})),
                        "HARD_STOP_item3")

    def test_07_guessed_header(self):
        self.assertStop(mut(lambda b: b["consumer"]["header"].update(
            status="GUESSED")), "HARD_STOP_item3")

    def test_08_header_unhashed(self):
        self.assertStop(mut(lambda b: b["consumer"]["header"].update(
            evidence_sha256="x")), "HARD_STOP_item3")

    def test_09_chosen_below_header(self):
        def f(b):
            b["region"]["chosen_size"] = HDR - 1
            b["encoding"]["chosen_hex"] = struct.pack("<I", HDR - 1).hex()
            b["readback"]["capture_length"] = HDR - 1
        self.assertStop(mut(f), "below_header")

    def test_10_missing_paddr(self):
        self.assertStop(mut(lambda b: b["consumer"].update(paddr={})),
                        "HARD_STOP_item4")

    def test_11_paddr_defined_unknown(self):
        self.assertStop(mut(lambda b: b["consumer"]["paddr"].update(
            defined_for_target=None)), "HARD_STOP_item4")

    def test_12_paddr_defined_true_stops_dt_gate(self):
        self.assertStop(mut(lambda b: b["consumer"]["paddr"].update(
            defined_for_target=True)), "separate_adjudication")

    def test_13_ramoops_origin(self):
        self.assertStop(mut(lambda b: b["region"].update(
            origin="android_ramoops")), "origin_not")

    def test_14_ramoops_relabelled_still_rejected(self):
        self.assertStop(mut(lambda b: b["region"].update(
            reused_ramoops=True)), "ramoops_reuse")

    def test_15_other_owner(self):
        self.assertStop(mut(lambda b: b["region"].update(
            other_owners=["synthetic-other"])), "other_owners")

    def test_16_not_clearable(self):
        self.assertStop(mut(lambda b: b["region"].update(clearable=False)),
                        "clearable_not_proven")

    def test_17_clear_consequence_unassessed(self):
        self.assertStop(mut(lambda b: b["region"].update(
            clear_consequence_assessed=False)), "clear_consequence")

    def test_18_runtime_placement_unconfirmed(self):
        self.assertStop(mut(lambda b: b["region"].update(
            runtime_placement_confirmed=False)), "runtime_placement")

    def test_19_pool_not_excluded(self):
        self.assertStop(mut(lambda b: b["region"].update(
            pool_excluded=False)), "pool_excluded_not_proven")

    def test_20_adt_not_excluded(self):
        self.assertStop(mut(lambda b: b["region"].update(
            adt_excluded=False)), "adt_excluded_not_proven")

    def test_21_four_cell_declared(self):
        self.assertStop(mut(lambda b: b["encoding"].update(
            provenance="linux_2plus2_cells")), "provenance_not")

    def test_22_four_cell_disguised_as_xnu(self):
        # Linux 2+2 big-endian cells: also 16 B, passes any length guard,
        # but XNU-decode != evidenced interval -> rejected.
        cells = struct.pack(">IIII", 0, BASE, 0, REG)
        self.assertEqual(len(cells), 16)
        self.assertNotEqual(struct.unpack("<QQ", cells), (BASE, REG))
        self.assertStop(mut(lambda b: b["encoding"].update(
            reg_hex=cells.hex())), "reg_decode_mismatch")

    def test_23_unknown_provenance(self):
        self.assertStop(mut(lambda b: b["encoding"].pop("provenance")),
                        "provenance_not")

    def test_24_big_endian_reg(self):
        self.assertStop(mut(lambda b: b["encoding"].update(
            reg_hex=struct.pack(">QQ", BASE, REG).hex())),
            "reg_decode_mismatch")

    def test_25_reg_wrong_length(self):
        self.assertStop(mut(lambda b: b["encoding"].update(
            reg_hex=struct.pack("<Q", BASE).hex())), "reg_not_16")

    def test_26_chosen_exceeds_reg(self):
        def f(b):
            b["region"]["chosen_size"] = REG + 1
            b["encoding"]["chosen_hex"] = struct.pack("<I", REG + 1).hex()
            b["readback"]["capture_length"] = REG + 1
        self.assertStop(mut(f), "exceeds_reg")

    def test_27_uint64_overflow(self):
        self.assertStop(mut(lambda b: b["region"].update(
            base=(1 << 64) - 1)), "overflows")

    def test_28_readback_after_next_boot(self):
        def f(b):
            b["readback"]["events"] = [
                {"seq": 1, "type": "panic_recorded"},
                {"seq": 2, "type": "xnu_next_boot_started"},
                {"seq": 3, "type": "readback_completed"}]
        self.assertStop(mut(f), "not_between_panic")

    def test_29_bzero_before_readback(self):
        def f(b):
            b["readback"]["events"] = [
                {"seq": 1, "type": "panic_recorded"},
                {"seq": 2, "type": "panic_bzero"},
                {"seq": 3, "type": "readback_completed"},
                {"seq": 4, "type": "xnu_next_boot_started"}]
        self.assertStop(mut(f), "clearing_event_before")

    def test_30_printf_only_is_not_readback(self):
        self.assertStop(mut(lambda b: b["readback"].update(
            method="xnu_magic_printf")), "method_not_pre_xnu")

    def test_31_relies_on_early_exit(self):
        self.assertStop(mut(lambda b: b["readback"].update(
            relies_on_early_exit=True)), "early_exit")

    def test_32_partial_capture(self):
        self.assertStop(mut(lambda b: b["readback"].update(
            capture_length=CHOSEN - 1)), "does_not_cover")

    def test_33_capture_unhashed(self):
        self.assertStop(mut(lambda b: b["readback"].update(
            capture_sha256=None)), "capture_unhashed")

    def test_34_event_seq_not_increasing(self):
        self.assertStop(mut(lambda b: b["readback"]["events"][1].update(
            seq=1)), "not_strictly_increasing")

    def test_35_no_next_boot_in_log(self):
        self.assertStop(mut(lambda b: b["readback"].update(
            events=b["readback"]["events"][:2])), "not_exactly_once")

    def test_36_binding_mismatch(self):
        self.assertStop(mut(lambda b: b["region"].update(
            binding_id="SYNTHETIC-OTHER")), "binding_mismatch")

    def test_37_placement_unclosed(self):
        self.assertStop(mut(lambda b: b["consumer"].update(
            placement_closed=False)), "placement_unclosed")

    def test_38_non_synthetic_refused(self):
        self.assertStop(mut(lambda b: b.update(synthetic=False)),
                        "non_synthetic")

    def test_39_input_cannot_self_approve(self):
        self.assertStop(mut(lambda b: b.update(
            claims_formal_approval=True)), "self_approve")

    def test_40_malformed_never_raises(self):
        for bad in (None, [], "x", 1, {"synthetic": True}):
            self.assertStop(evaluate(bad))


if __name__ == "__main__":
    unittest.main(verbosity=2)
