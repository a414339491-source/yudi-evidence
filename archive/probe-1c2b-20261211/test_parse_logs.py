#!/usr/bin/env python3
"""Host simulation tests. ALL fixtures are synthetic with invented
addresses; none is a yudi value and none may be copied into any ledger."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_logs as P

SYNTH_1C = [
    "01-01 00:00:00.000     0     0 I         : Machine model: Synthetic Board",
    "Zone ranges:",
    "  DMA      [mem 0x0000000010000000-0x000000001fffffff]",
    "  Normal   [mem 0x0000000080000000-0x00000000ffffffff]",
    "Reserved memory: created CMA memory pool at 0x0000000020000000, size 32 MiB",
    "OF: reserved mem: initialized node fake_a_region, compatible id shared-dma-pool",
    "Reserved memory: created CMA memory pool at 0x0000000024000000, size 8 MiB",
    "OF: reserved mem: initialized node fake_b_region, compatible id shared-dma-pool",
    "Memory: 1000000K/2000000K available (1K kernel code)",
]


class T1C(unittest.TestCase):
    def test_pools_nodes_zones(self):
        r = P.parse_1c(SYNTH_1C)
        self.assertEqual((r["pool_count"], r["node_count"]), (2, 2))
        self.assertEqual(len(r["zones"]), 2)
        self.assertTrue(r["boot_segment_present"])
        self.assertEqual(r["memory"]["total_kib"], 2000000)

    def test_mib_size_is_floor_not_exact(self):
        r = P.parse_1c(SYNTH_1C)
        self.assertFalse(r["cma_pools"][0]["size_exact"])
        self.assertEqual(r["cma_pools"][0]["size_reported"], 32 * 1024**2)

    def test_strict_interleave_pairing_labelled(self):
        r = P.parse_1c(SYNTH_1C)
        self.assertEqual(r["pairing_status"], "order_inferred_not_proven")
        self.assertEqual(r["pairing"][0]["node"], "fake_a_region")

    def test_broken_order_not_paired(self):
        lines = [SYNTH_1C[4], SYNTH_1C[6], SYNTH_1C[5], SYNTH_1C[7]]
        r = P.parse_1c(lines)
        self.assertEqual(r["unpaired_pools"], 1)  # first pool not hard-paired
        self.assertEqual(len(r["pairing"]), 1)

    def test_count_mismatch_not_paired(self):
        r = P.parse_1c(SYNTH_1C[:6] + [SYNTH_1C[6]])
        self.assertEqual(r["unpaired_pools"], 1)  # trailing pool stays unpaired

    def test_non_cma_nodes_do_not_break_pairing(self):
        lines = [SYNTH_1C[5]] + SYNTH_1C[4:8]  # extra initialized node first
        r = P.parse_1c(lines)
        self.assertEqual((len(r["pairing"]), r["unpaired_pools"]), (2, 0))

    def test_rolled_buffer_flagged(self):
        r = P.parse_1c(SYNTH_1C[4:])
        self.assertFalse(r["boot_segment_present"])
        self.assertIsNone(r["machine_model"])

    def test_overlap_detected(self):
        lines = ["Reserved memory: created CMA memory pool at 0x20000000, size 64 MiB",
                 "Reserved memory: created CMA memory pool at 0x22000000, size 8 MiB"]
        self.assertEqual(len(P.parse_1c(lines)["pool_overlaps_reported"]), 1)

    def test_overflow_no_wrap(self):
        r = P.region((1 << 64) - 16, 1024)
        self.assertIsNone(r["end_exclusive"])
        self.assertIn("overflow_u64", r["flags"])

    def test_zero_and_inverted(self):
        self.assertIn("zero_size", P.region(0x1000, 0)["flags"])
        r = P.parse_1c(["  Normal   [mem 0x2000-0x1000]"])
        self.assertIn("inverted_range", r["zones"][0]["flags"])

    def test_fdt_crosscheck(self):
        r = P.parse_1c(SYNTH_1C, {"fake_a_region": 32 * 1024**2 + 4096,
                                   "fake_b_region": 99 * 1024**2})
        c = {x["node"]: x["consistent"] for x in r["fdt_size_crosscheck"]}
        self.assertEqual(c, {"fake_a_region": True, "fake_b_region": False})

    def test_comma_in_node_name(self):
        r = P.parse_1c(["OF: reserved mem: initialized node linux,cma, compatible id shared-dma-pool"])
        self.assertEqual(r["initialized_nodes"][0]["name"], "linux,cma")

    def test_empty_is_valid_negative(self):
        r = P.parse_1c([])
        self.assertEqual((r["pool_count"], r["node_count"]), (0, 0))


SYNTH_2B = [
    "(bootloader) RAM Entry 0 Base: 0x80000000 Size: 0x40000000",
    "(bootloader) Memory Base Address: 0x80000000",
    "(bootloader) Apply Overlay total time 12 ms",
    "(bootloader) serialno=[REDACTED] cmdline=androidboot.fake=1",
    "(bootloader) unrelated chatter",
]


class T2B(unittest.TestCase):
    def test_ram_entry_and_prefix(self):
        r = P.parse_2b(SYNTH_2B)
        self.assertEqual(r["ram_entries"][0]["base"], 0x80000000)
        self.assertTrue(r["supplies_e1"])

    def test_sensitive_line_dropped_whole(self):
        r = P.parse_2b(SYNTH_2B)
        self.assertEqual(r["sensitive_lines_dropped"], 1)
        self.assertNotIn("FAKE123456", json.dumps(r))

    def test_no_ram_lines_valid_negative(self):
        r = P.parse_2b(["(bootloader) hello", "(bootloader) DTB fixup done"])
        self.assertFalse(r["supplies_e1"])
        self.assertEqual(len(r["keyword_excerpt"]), 1)

    def test_add_base(self):
        r = P.parse_2b(["Add Base: 0x90000000 Available Length: 0x10000000"])
        self.assertEqual(r["add_base_regions"][0]["size_reported"], 0x10000000)

    def test_excerpt_cap(self):
        r = P.parse_2b(["Memory line %d" % i for i in range(P.MAX_EXCERPT_LINES + 5)])
        self.assertTrue(r["excerpt_truncated"])
        self.assertEqual(len(r["keyword_excerpt"]), P.MAX_EXCERPT_LINES)


class TCLI(unittest.TestCase):
    def run_cli(self, args, content=b"Machine model: Synthetic\n"):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(content)
            path = fh.name
        try:
            return subprocess.run([sys.executable,
                                   os.path.join(os.path.dirname(__file__), "parse_logs.py"),
                                   "1c", path] + args, capture_output=True, text=True)
        finally:
            os.unlink(path)

    def test_f9_mandatory(self):
        self.assertNotEqual(self.run_cli([]).returncode, 0)

    def test_f9_and_hash_in_output(self):
        p = self.run_cli(["--f9-source", "synthetic", "--f9-version", "none",
                          "--f9-time", "2026-12-11T00:00+08:00"])
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout)
        self.assertEqual(r["f9"]["source"], "synthetic")
        self.assertEqual(len(r["input"]["sha256"]), 64)

    def test_oversize_input_fail_stop(self):
        p = self.run_cli(["--f9-source", "s", "--f9-version", "v", "--f9-time", "t"],
                         content=b"x" * (P.CAPS["1c"] + 1))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("FAIL_STOP", p.stderr + p.stdout)

    def test_oversize_line_skipped_counted(self):
        p = self.run_cli(["--f9-source", "s", "--f9-version", "v", "--f9-time", "t"],
                         content=b"y" * 5000 + b"\nMachine model: Synthetic\n")
        r = json.loads(p.stdout)
        self.assertEqual(r["input"]["oversize_lines_skipped"], 1)


class TReadOnly(unittest.TestCase):
    def test_no_device_or_network_code(self):
        with open(os.path.join(os.path.dirname(__file__), "parse_logs.py")) as fh:
            src = fh.read()
        code = "\n".join(l for l in src.splitlines()
                         if l.startswith(("import ", "from ")))
        self.assertEqual(sorted(code.split()), sorted(
            "import argparse import hashlib import json import re import sys".split()))
        for bad in ("os.system", "Popen", "exec(", "eval("):
            self.assertNotIn(bad, src, bad)
        self.assertNotIn('"w"', src)
        self.assertNotIn("'w'", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
