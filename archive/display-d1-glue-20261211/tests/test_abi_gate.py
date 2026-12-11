#!/usr/bin/env python3
"""Self-written tests for tools/abi_gate.py; synthetic data only."""
import hashlib, importlib.util, json, pathlib, sys
root = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("gate", root/"tools/abi_gate.py")
gate = importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)
ran = passed = 0
def t(name, ok):
    global ran, passed; ran += 1; passed += bool(ok)
    if not ok: print("FAIL", name)

current = json.loads((root/"attestation-current.json").read_text())
r = gate.evaluate(current, None)
t("current D1a refused", bool(r))
t("refusal names 0/24 offsets", sum("offsets_verified" in x for x in r) == 3)
t("refusal names targets", any("slot_targets_verified=215" in x for x in r))
t("refusal names diversity", any("diversity_verified=479" in x for x in r))

header = b"// synthetic complete header for gate logic only\n"
full = dict(current, slot_targets_verified=483, diversity_verified=483,
            display_offsets_verified=10, request_offsets_verified=11,
            notify_offsets_verified=3, instance_size_verified=True,
            diversity_318_320_361_362_decided_with_basis=True,
            cancel_swaps_after_timeout_pure_handled=True,
            prototypes_type_checked=True, compliant_route_documented=True,
            header_sha256=hashlib.sha256(header).hexdigest(),
            evidence_report_sha256="0"*64)
t("complete synthetic accepted", gate.evaluate(full, header) == [])
t("hash mismatch refused", bool(gate.evaluate(full, header+b"x")))
t("error gate as header refused",
  any("hard gate" in x for x in gate.evaluate(
      dict(full, header_sha256=hashlib.sha256(b"#error x").hexdigest()), b"#error x")))
t("embedded table key refused", bool(gate.evaluate(dict(full, slot_targets=[1,2]), header)))
t("address key refused", bool(gate.evaluate(dict(full, base_address=1), header)))
t("one missing flag refused", bool(gate.evaluate(dict(full, instance_size_verified=False), header)))
t("482/483 refused", bool(gate.evaluate(dict(full, diversity_verified=482), header)))
print(f"abi_gate: ran {ran} passed {passed}")
sys.exit(0 if ran == passed else 1)
