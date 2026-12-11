#!/usr/bin/env python3
"""Isolated yudi source-storage archive entry draft (2026-12-10).

Checkable landing shape only: it verifies the manifest's present sources
by SHA-256, then fails closed on the unadjudicated component closure,
missing yudi providers, real-policy prerequisites, and same-build XNU
context, in that order. It never generates a key/policy/archive, invents
a window/geometry/identity, uses another board, or accepts an empty
components closure. --plan prints the structural plan and still builds
nothing. Production compilation requires the missing units plus separate
approval; no stub provider is supplied here.
"""
import argparse, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

def fail(msg):
    print(f"FIRST_ERROR: {msg}", file=sys.stderr); return 2

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", action="store_true", help="structural plan only; builds nothing")
    p.add_argument("--windows", help="adjudicated order; no default")
    p.add_argument("--policy-dir", type=Path)
    p.add_argument("--xnu-obj", type=Path)
    a = p.parse_args()
    m = json.loads((HERE / "archive-manifest.json").read_text())
    for u in m["present_units"]:
        f = (HERE / u["source"]).resolve()
        if not f.is_file(): return fail(f"present source missing: {u['unit']}")
        if hashlib.sha256(f.read_bytes()).hexdigest() != u["sha256"]:
            return fail(f"present source hash mismatch: {u['unit']}")
    print(f"PRESENT={len(m['present_units'])} MISSING={len(m['missing_units'])} "
          f"COMPONENTS={m['components_include']['status']}")
    if a.plan:
        for u in m["present_units"]: print("unit present:", u["unit"])
        for u in m["missing_units"]: print("unit missing:", u)
        print("PLAN_ONLY: no archive, policy, or key generated"); return 0
    # Real order: closure first, so an empty/unadjudicated closure can
    # never be laundered into a build by supplying later inputs.
    if m["components_include"]["status"] != "adjudicated":
        return fail("components.include closure unadjudicated (soc include=[] replaces arch list; empty closure refused)")
    if m["missing_units"]:
        return fail("yudi provider missing: " + m["missing_units"][0])
    if not a.windows:
        return fail("window set/order not adjudicated: pass --windows (no default)")
    if a.policy_dir is None:
        return fail("real policy directory missing: pass --policy-dir")
    if a.xnu_obj is None:
        return fail("same-build XNU context missing: pass --xnu-obj")
    return fail("production compilation not implemented in isolated draft; separate approval required")

if __name__ == "__main__":
    raise SystemExit(main())
