#!/usr/bin/env python3
"""Synthetic completeness/consistency checks for inventory.json. Offline only."""
import copy, json, pathlib, collections, sys
HERE=pathlib.Path(__file__).parent
REQ=["id","device","field","read","level","prereq","batch","hang","parser","approval"]
LEVELS={"纯观测","普通读","副作用读","含写"}
READONLY={"p0-vbus","p1a-gcc-merged","k1b-se13-geni","p1b1-smmu-idr","p1b2-smmu-smr","p1c-cmddb-merged"}
WINDOWS={"gcc":(0x100000,0x1F4200),"se13":(0xA94000,0x4000),
         "smmu":(0x15000000,0x100000),"cmddb":(0x80860000,0x20000)}
EXCL_GCC={0x100000+x for x in (0x49008,0x7A000,0x9C010,8,0xC)}

def check(doc):
    e=[]; items=doc["items"]; ids=[i["id"] for i in items]
    if len(ids)!=len(set(ids)): e.append("duplicate id")
    for i in items:
        for f in REQ:
            if not str(i.get(f,"")).strip(): e.append(f"{i.get('id')}: missing {f}")
        if i["level"] not in LEVELS: e.append(f"{i['id']}: bad level")
        if i["approval"]!="UNAPPROVED": e.append(f"{i['id']}: not UNAPPROVED")
        if i["batch"] in READONLY and i["level"] not in ("纯观测","普通读"):
            e.append(f"{i['id']}: {i['level']} in readonly batch")
        if i["batch"]=="p0-vbus" and i["level"]!="纯观测": e.append(f"{i['id']}: p0 not pure")
        if i["batch"]=="w-kb-rom" and i["level"]!="含写": e.append(f"{i['id']}: write batch non-write")
        if i["batch"]=="NO-BATCH-BLOCKED" and i["parser"]!="NONE":
            e.append(f"{i['id']}: blocked item has line type")
        if i["batch"]!="NO-BATCH-BLOCKED" and i["parser"]=="NONE":
            e.append(f"{i['id']}: scheduled item has no line type")
        if i["level"]=="含写" and i["batch"] in READONLY: e.append(f"{i['id']}: write smuggled")
        if i.get("window") and i.get("addr") is not None:
            b,s=WINDOWS[i["window"]]
            if not (b<=i["addr"]<b+s) or i["addr"]%4: e.append(f"{i['id']}: addr outside/unaligned")
            if i["addr"] in EXCL_GCC: e.append(f"{i['id']}: excluded GCC offset back")
    # one window per MMIO batch
    bw=collections.defaultdict(set)
    for i in items:
        if i.get("window"): bw[i["batch"]].add(i["window"])
    for b,w in bw.items():
        if len(w)>1: e.append(f"{b}: multiple windows {w}")
    # register dedup (CMD DB items share region base by design; check reg batches)
    for b in ("p1a-gcc-merged","k1b-se13-geni","p1b1-smmu-idr"):
        a=[i["addr"] for i in items if i["batch"]==b]
        if len(a)!=len(set(a)): e.append(f"{b}: duplicate register addr")
    by={i["id"]:i for i in items}
    if sum(1 for i in items if i.get("addr")==0x162008)!=1: e.append("shared vote not exactly once")
    if "BIT27" not in by["qup_vote_shared"]["field"] or "BIT15" not in by["qup_vote_shared"]["field"]:
        e.append("shared vote bits incomplete")
    names=[i["id"][6:] for i in items if i["id"].startswith("cmddb_") and i["id"] not in ("cmddb_head","cmddb_rsc_8")]
    if sorted(names)!=sorted(["ldob5","ldoc10","smpb10","ldob2","QUP1","SN2","SN0","SH0","MC0","ACV","CN0","SN3"]):
        e.append(f"cmddb union wrong {names}")
    if any(len(n)>8 for n in names): e.append("cmddb name >8B id")
    if "永不" not in by["cmddb_SN3"]["field"]: e.append("SN3 not fenced")
    for i in items:
        if i["batch"]=="k1b-se13-geni" and not any("p1a" in d for d in i["depends_on"]):
            e.append(f"{i['id']}: GENI without GCC dependency")
        if i["batch"]=="p1b2-smmu-smr" and not any("p1b1" in d for d in i["depends_on"]):
            e.append(f"{i['id']}: SMR without IDR dependency")
        if i["batch"]=="w-kb-rom" and "L13C" not in i["prereq"]:
            e.append(f"{i['id']}: write item without L13C gate")
    if [i["id"] for i in items if i["batch"]=="p1a-gcc-merged"][0]!="gdscr":
        e.append("GDSCR not first in GCC batch")
    if 0x800+4*120>0xC00: e.append("SMR cap overlaps S2CR")
    txt=json.dumps(doc,ensure_ascii=False)
    if "kb_rom_id" in [i["id"] for i in items if i["batch"] in READONLY]: e.append("ROM id in readonly")
    return e

def main():
    doc=json.loads((HERE/"inventory.json").read_text()); tests=[]
    def t(name,cond): tests.append((name,bool(cond)))
    base=check(doc); t("inventory clean", base==[])
    if base: print("BASE ERRORS",base)
    items=doc["items"]
    t("total 76",len(items)==76)
    lv=collections.Counter(i["level"] for i in items)
    bt=collections.Counter(i["batch"] for i in items)
    print("levels",dict(lv)); print("batches",dict(bt))
    t("levels 3/59/6/8",lv=={"纯观测":3,"普通读":59,"副作用读":6,"含写":8})
    t("gcc 34",bt["p1a-gcc-merged"]==34); t("cmddb 14",bt["p1c-cmddb-merged"]==14)
    t("geni 4",bt["k1b-se13-geni"]==4); t("write 3",bt["w-kb-rom"]==3)
    t("blocked 14",bt["NO-BATCH-BLOCKED"]==14)
    t("all UNAPPROVED",all(i["approval"]=="UNAPPROVED" for i in items))
    # synthetic mutations must each be caught
    def mut(fn):
        d=copy.deepcopy(doc); fn(d); return check(d)!=[]
    t("mut missing field",mut(lambda d:d["items"][0].update(hang="")))
    t("mut ROM into readonly",mut(lambda d:[i.update(batch="p1a-gcc-merged") for i in d["items"] if i["id"]=="kb_rom_id"]))
    t("mut side-effect into readonly",mut(lambda d:[i.update(batch="p1c-cmddb-merged",parser="X") for i in d["items"] if i["id"]=="usb_rail_state_rpmh"]))
    t("mut blocked gains line",mut(lambda d:[i.update(parser="USBP reg") for i in d["items"] if i["id"]=="dwc3_phy_qscratch"]))
    t("mut duplicate vote",mut(lambda d:d["items"].append(dict([i for i in d["items"] if i["id"]=="qup_vote_shared"][0],id="vote2"))))
    t("mut excluded AHB2PHY back",mut(lambda d:[i.update(addr=0x100000+0x7A000) for i in d["items"] if i["id"]=="clkref_en"]))
    t("mut addr out of window",mut(lambda d:[i.update(addr=0x999999) for i in d["items"] if i["id"]=="gdscr"]))
    t("mut GENI dep dropped",mut(lambda d:[i.update(depends_on=[]) for i in d["items"] if i["batch"]=="k1b-se13-geni"]))
    t("mut SMR dep dropped",mut(lambda d:[i.update(depends_on=[]) for i in d["items"] if i["batch"]=="p1b2-smmu-smr"]))
    t("mut L13C gate dropped",mut(lambda d:[i.update(prereq="x") for i in d["items"] if i["id"]=="kb_rom_id"]))
    t("mut SN3 unfenced",mut(lambda d:[i.update(field="SN3") for i in d["items"] if i["id"]=="cmddb_SN3"]))
    t("mut approved smuggled",mut(lambda d:d["items"][0].update(approval="APPROVED")))
    t("mut two windows one batch",mut(lambda d:[i.update(batch="p1a-gcc-merged") for i in d["items"] if i["batch"]=="k1b-se13-geni"]))
    t("mut GDSCR not first",mut(lambda d:d["items"].reverse()))
    for n,ok in tests: print(("PASS " if ok else "FAIL ")+n)
    bad=[n for n,ok in tests if not ok]
    print(f"{sum(ok for _,ok in tests)}/{len(tests)} PASS; first_error={bad[0] if bad else 'none'}")
    return 1 if bad else 0
if __name__=="__main__": sys.exit(main())
