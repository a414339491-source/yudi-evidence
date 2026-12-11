#!/usr/bin/env python3
"""Static check of b-rollback-dryrun-draft.py. Reads it; never runs it."""
import ast
import re
import sys
from pathlib import Path

DRAFT = Path(__file__).with_name("b-rollback-dryrun-draft.py")
src = DRAFT.read_text(encoding="utf-8")
tree = ast.parse(src)
fails = []

def check(name, ok, detail):
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    if not ok:
        fails.append(name)

imports = []
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        imports += [a.name for a in node.names]
    elif isinstance(node, ast.ImportFrom):
        imports.append(node.module or "")
check("imports-whitelist", imports == ["sys"], f"imports={imports} (only sys allowed)")

calls = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Name):
            calls.add(f.id)
        elif isinstance(f, ast.Attribute):
            calls.add(f"{getattr(f.value, 'id', '?')}.{f.attr}")
        else:
            calls.add("<other>")
check("calls-whitelist", calls <= {"print", "main", "sys.exit"},
      f"call targets={sorted(calls)} (print/main/sys.exit only; no process, file, network call)")

banned = [r"\bsubprocess\b", r"\bPopen\b", r"\bos\b", r"\bsystem\s*\(", r"\beval\b",
          r"\bexec\b", r"\bopen\s*\(", r"\bsocket\b", r"\bctypes\b", r"\bshutil\b",
          r"\bfastboot\b", r"\badb\b", r"__import__", r"\bcompile\s*\("]
hits = {p: len(re.findall(p, src)) for p in banned if re.search(p, src)}
check("banned-tokens", not hits, f"hits={hits or 'none'} (incl. device tool names)")

hard = [n for n in tree.body if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "EXECUTION_HARD_CLOSED" for t in n.targets)]
check("hard-closed-constant",
      len(hard) == 1 and isinstance(hard[0].value, ast.Constant) and hard[0].value.value is True,
      "EXECUTION_HARD_CLOSED = True, assigned exactly once")
reassign = [n for n in ast.walk(tree) if isinstance(n, (ast.AugAssign, ast.AnnAssign))
            and "EXECUTION_HARD_CLOSED" in ast.dump(n)]
check("hard-closed-never-reassigned", not reassign, "no aug/ann assignment to the constant")

main_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
first = main_fn.body[0]
returns3 = [n for n in ast.walk(first) if isinstance(n, ast.Return)
            and isinstance(n.value, ast.Constant) and n.value.value == 3]
check("refusal-is-first-statement",
      isinstance(first, ast.If) and "EXECUTION_HARD_CLOSED" in ast.dump(first.test) and len(returns3) == 1,
      "main() starts with hard-closed refusal returning 3, before any plan printing")

idents = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
         {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
env_hits = sorted(idents & {"environ", "getenv", "argparse", "input"})
check("no-unlock-channel", not env_hits, f"env/config/input hits={env_hits or 'none'}")

plan_node = next(n for n in tree.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "PLAN" for t in n.targets))
plan = ast.literal_eval(plan_node.value)
targets = [row[3] for row in plan]
blacklist = {"persist", "persistbak", "modemst1", "modemst2", "fsg", "fsc", "devinfo",
             "frp", "keystore", "countrycode", "secdata", "uefivarstore", "cdt", "ddr",
             "splash", "dip", "limits", "limits-cdsp", "connsec", "tzsc", "qmcs"}
base = {re.sub(r"_ab$", "", t) for t in targets}
check("plan-vs-blacklist", not (base & blacklist),
      f"intersection={sorted(base & blacklist) or 'none'}; plan rows={len(plan)}")
writes = [r for r in plan if r[2] == "write"]
erases = [r for r in plan if r[2] == "erase"]
check("audited-counts",
      len([r for r in plan if r[0].startswith('S4-')]) == 27 and len(erases) == 3
      and len(writes) == 41,  # 42 audited writes = crc pair (1 placeholder row) + 40 rows
      f"S4 rows=27, erase rows={len(erases)}, write rows={len(writes)} "
      "(crc pair is one UNRESOLVED row, so 41 rows = 42 audited writes)")
check("unresolved-marked", any("UNRESOLVED" in r[3] for r in plan)
      and all("unresolved" in r[4] for r in plan if r[0].startswith("S4-")),
      "crc pair and all 27 suffixes explicitly unresolved, none guessed")
check("no-lock-target", not any("lock" in t for t in targets), "no lock step in plan")

print()
print("RESULT:", "FAIL " + ",".join(fails) if fails else
      "PASS - no reachable device command exists in the draft: only sys imported, "
      "only print/main/sys.exit called, no device tool name present, refusal first.")
print("Note: draft itself was NOT run; this checker only parsed it.")
sys.exit(1 if fails else 0)
