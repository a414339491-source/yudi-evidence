#!/usr/bin/env python3
"""Synthetic tests for the UNAPPROVED naming gate. Real files are only
re-hashed read-only; mutations happen on in-memory copies."""
import copy, json, sys
from pathlib import Path
HERE=Path(__file__).parent; R=HERE.parents[1]; sys.path.insert(0,str(HERE))
import naming_gate as N
REG=json.loads((HERE/"registry-draft.json").read_text())
cases=[]
def case(n,f): cases.append((n,f))
def mut(fn):
 r=copy.deepcopy(REG); fn(r); return r
def bad(r,needle):
 e=N.check_registry(r); assert any(needle in x for x in e),(needle,e)
def reid(e): e["canonical_id"]=N.canonical(e)
E=lambda r,f,role: next(e for e in r["entries"] if e["family"]==f and e["role"]==role)

case("01 draft registry clean, files re-hashed",lambda: assert_eq(N.check_registry(REG,R),[]))
def assert_eq(a,b): assert a==b,(a,b)
case("02 10 entries, 6 wires, ids unique",lambda: (
 assert_eq(len(REG["entries"]),10),assert_eq(len(REG["wires"]),6),
 assert_eq(len({e['canonical_id'] for e in REG['entries']}),10)))
case("03 bare v2.2 hard-refused (6 artifacts)",lambda: (
 assert_eq(N.resolve(REG,"v2.2")[0],None),
 assert_in("ambiguous",N.resolve(REG,"v2.2")[1])))
def assert_in(a,b): assert a in b,(a,b)
case("04 probe-v22 and parsed/1 also ambiguous",lambda: [
 assert_eq(N.resolve(REG,x)[0],None) for x in ("probe-v22","yudi-probe-v2-parsed/1")])
case("05 unique filename alias resolves to one",lambda:
 assert_in("ufsgeo/source",N.resolve(REG,"g-probe-v22.c")[0]))
case("06 unknown/latest refused, not guessed",lambda: [
 assert_eq(N.resolve(REG,x)[0],None) for x in ("latest","v2.3","unified","")])
case("07 canonical id resolves to itself",lambda:
 assert_eq(N.resolve(REG,REG["entries"][6]["canonical_id"])[0],REG["entries"][6]["canonical_id"]))
# collision shapes
def t08():
 def f(r):
  e=copy.deepcopy(E(r,"gopx","parser")); e.update(family="ufsgeo",version="2.2-legacy-g1239",
   proposed_schema="yudi.probe.ufsgeo.parsed.v9"); reid(e); r["entries"].append(e)
 bad(mut(f),"version reuse")
case("08 same family/role/version, other hash = reuse",t08)
def t09():
 def f(r):
  e=copy.deepcopy(E(r,"gopx","parser")); e.update(version="2.3",
   proposed_schema="yudi.probe.gopx.parsed.v2.3"); reid(e); r["entries"].append(e)
 bad(mut(f),"same bytes")
case("09 same bytes, second identity refused",t09)
case("10 duplicate entry refused",lambda: bad(mut(lambda r:r["entries"].append(copy.deepcopy(r["entries"][0]))),"duplicate"))
def t11():
 def f(r): E(r,"base","source")["canonical_id"]=E(r,"base","source")["canonical_id"][:-56]
 bad(mut(f),"malformed")
case("11 truncated 8-hex hash in id refused",t11)
def t12():
 def f(r): e=E(r,"base","source"); e["version"]="2.2"
 bad(mut(f),"!= id")
case("12 field/id version mismatch refused",t12)
def t13():
 def f(r): e=E(r,"base","source"); e["family"]="probe"; reid(e)
 bad(mut(f),"unknown family")
case("13 unknown family refused",t13)
def t14():
 def f(r): e=E(r,"base","source"); e["origin"]="latest-build"; reid(e)
 bad(mut(f),"banned token")
case("14 mutable token latest in identity refused",t14)
def t15():
 def f(r): e=E(r,"gopx","source"); e["version"]="2.2-unapproved"; reid(e)
 bad(mut(f),"banned token")
case("15 approval status in identity refused",t15)
def t16():
 def f(r): e=E(r,"base","efi"); e.pop("config"); reid(e)
 bad(mut(f),"lacks build config")
case("16 efi without cfg refused",t16)
def t17():
 def f(r): e=E(r,"gopx","source"); e["wires_by_config"]={}
 bad(mut(f),"lacks wires_by_config")
case("17 source without cfg->wire map refused",t17)
case("18 unregistered accepted wire refused",lambda: bad(mut(
 lambda r:E(r,"base","parser")["accepts_wire"].append("yudi-probe-wire/1/base/v9")),"unregistered"))
case("19 bare wire v2.2 refused",lambda: bad(mut(lambda r:r["wires"].append("v2.2")),"not canonical"))
def t20():
 def f(r): E(r,"gopx","parser")["proposed_schema"]="yudi-probe-v2-parsed/1"
 bad(mut(f),"not family-scoped")
case("20 legacy colliding schema as proposed refused",t20)
def t21():
 def f(r): E(r,"gopx","parser")["proposed_schema"]="yudi.probe.ufsgeo.parsed.v2.2-legacy-e1432"
 bad(mut(f),"schema family")
case("21 cross-family schema refused",t21)
def t22():
 r=copy.deepcopy(REG)
 e=copy.deepcopy(REG["entries"][2]); e.update(version="2.1-r2",sha256="0"*64); reid(e)
 r["entries"].append(e); bad(r,"schema reused")
case("22 proposed schema reuse refused",t22)
case("23 hash drift vs file = STOP",lambda: (
 lambda r: assert_in("sha256 drift"," ".join(N.check_registry(r,R))))(
 mut(lambda r:(E(r,"base","source").update(sha256="1"*64),reid(E(r,"base","source"))))))
case("24 bytes drift refused",lambda: (
 lambda r: assert_in("bytes drift"," ".join(N.check_registry(r,R))))(
 mut(lambda r:E(r,"base","source").update(bytes=1))))
case("25 missing pinned path refused",lambda: (
 lambda r: assert_in("unavailable"," ".join(N.check_registry(r,R))))(
 mut(lambda r:E(r,"base","source").update(path="no/such.c"))))
case("26 approval mark stripped refused",lambda: bad(mut(
 lambda r:r.update(approval_status="APPROVED")),"UNAPPROVED"))
case("27 alias to unregistered refused",lambda: bad(mut(
 lambda r:r["legacy_aliases"].update(x=["yudi-probe/1/base/source/v9/x/sha256-"+"2"*64])),"unregistered"))
# banners
G=E(REG,"gopx","source"); U=E(REG,"ufsgeo","source")
B=lambda e,w,c,s="UNAPPROVED":f"[probe/start] id={e['canonical_id']} wire={w} cfg={c} status={s}"
case("28 gopx-on banner clean",lambda: assert_eq(N.check_banner(REG,
 B(G,"yudi-probe-wire/1/gopx/v2.2-legacy-e1432","gopx-on")),[]))
case("29 same source gopx-off = base wire, clean",lambda: assert_eq(N.check_banner(REG,
 B(G,"yudi-probe-wire/1/base/v2.1","gopx-off")),[]))
case("30 gopx-on claiming ufsgeo wire refused",lambda: assert_in("cross-family",
 " ".join(N.check_banner(REG,B(G,"yudi-probe-wire/1/ufsgeo/v2.2-legacy-g1239","gopx-on")))))
case("31 undeclared cfg refused",lambda: assert_in("not declared",
 " ".join(N.check_banner(REG,B(U,"yudi-probe-wire/1/ufsgeo/v2.2-legacy-g1239","turbo")))))
case("32 legacy substring banner refused",lambda: assert_in("not exact",
 " ".join(N.check_banner(REG,"[probe-v2/start] yudi read-only probe v2.2 (offline draft)"))))
case("33 banner with trailing v2.2 comment refused",lambda: assert_in("not exact",
 " ".join(N.check_banner(REG,B(U,"yudi-probe-wire/1/ufsgeo/v2.2-legacy-g1239","default")+" v2.2"))))
case("34 parser id as banner source refused",lambda: assert_in("not a source",
 " ".join(N.check_banner(REG,B(E(REG,"ufsgeo","parser"),"yudi-probe-wire/1/ufsgeo/v2.2-legacy-g1239","default")))))
case("35 uppercase/short hash id refused",lambda: bad(mut(
 lambda r:E(r,"base","source").update(canonical_id=E(r,"base","source")["canonical_id"].upper())),"malformed"))
def t36():
 # future family-scoped bump is representable without touching legacy
 r=copy.deepcopy(REG); r["wires"].append("yudi-probe-wire/1/gopx/v2.3")
 e={"family":"gopx","role":"parser","version":"2.3","origin":"future-batch",
    "path":"x.py","bytes":3,"sha256":"3"*64,
    "accepts_wire":["yudi-probe-wire/1/gopx/v2.3"],
    "proposed_schema":"yudi.probe.gopx.parsed.v2.3"}; reid(e); r["entries"].append(e)
 assert_eq(N.check_registry(r),[])
case("36 future per-family v2.3 representable",t36)
def t37():
 # two EFI configs of one version are distinct, not version reuse
 r=copy.deepcopy(REG)
 for c,h in (("gopx-on","4"*64),("gopx-off","5"*64)):
  e={"family":"gopx","role":"efi","version":"2.2-legacy-e1432",
     "origin":"cont-20261211-1432-e","config":c,"path":"x.efi","bytes":3,"sha256":h}
  reid(e); r["entries"].append(e)
 assert_eq(N.check_registry(r),[])
case("37 efi cfg pair distinct (synthetic hashes)",t37)

fails=0
for n,f in cases:
 try: f(); print("PASS",n)
 except Exception as ex: fails+=1; print("FAIL",n,repr(ex))
print(f"ran={len(cases)} passed={len(cases)-fails} failed={fails} "
      f"first_error={'see FAIL above' if fails else 'none'}")
sys.exit(1 if fails else 0)
