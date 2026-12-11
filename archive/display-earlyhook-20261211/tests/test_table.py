import json, pathlib, re
r = pathlib.Path(__file__).resolve().parents[1]
d = json.loads((r / "abi-table.json").read_text())
gate = (r / "src/AbiHardGate.h").read_text()
spec = (r / "src/EarlyHookSpec.h").read_text()
c = []
def ck(x): c.append(bool(x))
o = d["offsets"]
ck(len(o) == 24)
ck([sum(1 for i in o if i["group"] == g) for g in ("display", "request", "notify")] == [10, 11, 3])
ck(len({(i["group"], i["field"]) for i in o}) == 24)
ck(all(i["public_determinable"] is False for i in o))
ck(d["offsets_determinable"] == 0 and d["offsets_total"] == 24)
ck(all("value" not in i and "offset" not in i and "address" not in i for i in o))
ck(sum(1 for i in o if i["upstream_constant_name"]) == 16)
b = d["bindings"]
ck(len(b["iosurface_declared"]) == 8 and len(b["family_declared"]) == 5 and len(b["ioav_declared"]) == 3)
ck(len(b["legacy_body_not_declared"]) == 4)
ck(b["declared_total"] == 16 and b["total"] == 20 and b["supplied"] == 0)
ck(d["gate_open"] is False and not d["kernel_compiled"] and not d["run"])
ck("#error" in gate and "0/24" in gate)
ck(not re.search(r"0x[0-9a-fA-F]{3,}", gate + spec))
ck("__asm__" not in spec and "OSKextLoad" not in spec)  # model calls nothing
ck("NOT adopted" in d["undelivered_audit"]["ledger.json"])
ck(len(d["sources"]) == 3 and all(len(s["sha256"]) == 64 for s in d["sources"]))
print(f"abi table tests {sum(c)}/{len(c)}")
raise SystemExit(0 if all(c) else 1)
