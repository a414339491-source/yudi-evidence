import adt_gate,copy,json,pathlib
D=pathlib.Path(__file__).parent; m=json.loads((D/"manifest.json").read_text()); t=(D/"yudi-adt-draft.dts.in").read_text()
cases=[]
cases.append(("draft passes", adt_gate.check()==[]))
cases.append(("formal refused M+tokens", len(adt_gate.check(formal=True))>=2))
m2=copy.deepcopy(m); m2["rows"]=[r for r in m2["rows"] if r["tier"]!="M"]
t2=t.replace("@MISSING:DRAM_BASE@","0").replace("@MISSING:DRAM_SIZE@","0").replace("@MISSING:TIMEBASE_ADJUDICATED@","1").replace("@MISSING:CTRR_ADJUDICATED@","0")
cases.append(("cluster w/o topology refused", any("topology" in e for e in adt_gate.check(m2,t2,True,False))))
cases.append(("synthetic closed passes", adt_gate.check(m2,t2,True,True)==[]))
cases.append(("timebase guess refused", bool(adt_gate.check(m2,t2.replace("timebase-frequency = <1>","timebase-frequency = <19200000>"),True,True))))
cases.append(("6050 refused", bool(adt_gate.check(m2,t2+" 6050",True,True))))
# arm-io arithmetic
cases.append(("low windows base0", all(a & ~((1<<24)-1)==0 for a in (0xa94000,0x187000,0x19c000))))
cases.append(("intc base nonzero", 0x17100000 & ~((1<<24)-1)==0x17000000))
for n,ok in cases: print(("PASS " if ok else "FAIL ")+n)
print(f"{sum(o for _,o in cases)}/{len(cases)}"); raise SystemExit(0 if all(o for _,o in cases) else 1)
