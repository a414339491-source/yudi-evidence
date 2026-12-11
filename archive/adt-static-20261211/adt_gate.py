#!/usr/bin/env python3
"""Refuse formal ADT while M-tier gaps/tokens remain; check arm-io rule."""
import json,sys,pathlib,re
D=pathlib.Path(__file__).parent
def check(manifest=None,draft=None,formal=False,topology=False):
    m=manifest or json.loads((D/"manifest.json").read_text())
    t=draft if draft is not None else (D/"yudi-adt-draft.dts.in").read_text()
    errs=[]
    miss=[r["id"] for r in m["rows"] if r["tier"]=="M"]
    toks=re.findall(r"@MISSING:([A-Z_]+)@",t)
    if formal and miss: errs.append(f"M-tier gaps: {','.join(miss)}")
    if formal and toks: errs.append(f"tokens: {','.join(toks)}")
    if formal and "cluster-type" in t and not topology: errs.append("cluster-type without topology confirmation (M18)")
    # arm-io: exported (adt-name) reg below 16MiB -> base 0
    for name,addr in [("se13",0xa94000),("gcc",0x187000),("clkref",0x19c000)]:
        if addr & ~((1<<24)-1) == 0 and re.search(rf'{name}[^}}]*unixnu,adt-name',t,re.S):
            errs.append(f"low-address {name} exported")
    if re.search(r'timebase-frequency\s*=\s*<(19200000|24000000)>',t): errs.append("timebase guess filled")
    if "6050" in t or "unique-chip-id =" in t: errs.append("identity value present")
    return errs
if __name__=="__main__":
    formal="--formal" in sys.argv
    e=check(formal=formal)
    print(("REFUSED: "+"; ".join(e)) if e else ("draft OK (not formal)" if not formal else "formal OK"))
    sys.exit(2 if e else 0)
