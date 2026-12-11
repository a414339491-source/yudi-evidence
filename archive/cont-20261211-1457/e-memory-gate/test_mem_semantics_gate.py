import copy, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from mem_semantics_gate import classify
HOST = pathlib.Path.home()/"workspace/yudi-prep/cont-batch-20261211-1248/b-c-host.json"
PARSER = pathlib.Path.home()/"workspace/yudi-prep/cont-batch-20261211-1248/b-probe-parser-unified-v22.py"
GATE = pathlib.Path.home()/"workspace/yudi-prep/cont-20261211-1439/d-gate-mem/gate_mem.py"
base = json.loads(HOST.read_text())
anchors = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (PARSER, GATE)}
R=[]; 
def t(name, cond): R.append((name, bool(cond)))
def mut(fn):
    d=copy.deepcopy(base); fn(d["fdt_summaries"][0]); return classify(d)
def node(f, stem): return next(n for n in f["reserved_nodes"] if n["name"].split("@")[0]==stem)

r=classify(base)
t("host reference semantics OK, no errors/anomalies", r["verdict"]=="SEMANTICS-OK-UNPROVEN" and not r["errors"] and not r["anomalies"])
t("counts 37 fixed+1 disabled+14 dynamic+2 inert", r["counts"]=={"FIXED-ENABLED":37,"DISABLED-WITH-REG":1,"INERT-NO-REG-NO-SIZE":2,"DYNAMIC-SIZE-ONLY":14,"MEMRESERVE":0})
t("14 CMA no-reg is expected, not error (N2)", all(x["ranges"]==[] for x in r["nodes"] if x["class"]=="DYNAMIC-SIZE-ONLY") and r["e2_allocated_addresses"]=="missing")
t("trust_ui+ramoops_region inert, no range invented (N1/N3)", [x["stem"] for x in r["nodes"] if x["class"]=="INERT-NO-REG-NO-SIZE"]==["trust_ui_vm_region","ramoops_region"] and not any("trust_ui_vm_region" in x["id"] or x["id"]=="ramoops_region" for x in r["conservative_forbidden"]))
t("disabled mpss kept conservative, not released", any(x["class"]=="DISABLED-WITH-REG" for x in r["conservative_forbidden"]) and len(r["conservative_forbidden"])==38)
t("E4 still missing, hardware_evidence False", r["e4_reuse_protection"].startswith("missing") and r["hardware_evidence"] is False and r["approved"] is False)
t("candidate interval absent from gate source", "e0b00000" not in (pathlib.Path(__file__).parent/"mem_semantics_gate.py").read_text() and "4af3000" not in (pathlib.Path(__file__).parent/"mem_semantics_gate.py").read_text())
# synthetic runtime shapes (addresses are obvious synthetics, not board values)
r=mut(lambda f: f.update(memreserve=[{"base":0x100000000,"size":0x1000},{"base":0x100100000,"size":0x2000}]))
t("memreserve separate list enters forbidden (parser _e6 omits it)", r["counts"]["MEMRESERVE"]==2 and len(r["conservative_forbidden"])==40 and not r["errors"])
r=mut(lambda f: node(f,"linux,cma").update(reg=[{"base":0x100000000,"size":0x2000000}]))
t("CMA with runtime reg = anomaly for review, not error", not r["errors"] and any("ABL/DT" in a for a in r["anomalies"]))
r=mut(lambda f: node(f,"trust_ui_vm_region").update(reg=[{"base":0x100000000,"size":0x100000}]))
t("measured trust_ui reg flagged human review (not silent)", not r["errors"] and any("human review" in a for a in r["anomalies"]))
r=mut(lambda f: node(f,"ramoops_region").update(size=0x400000))
t("ramoops_region gains size = anomaly, dynamic", not r["errors"] and any("ramoops_region" in a for a in r["anomalies"]))
r=mut(lambda f: node(f,"mpss_region").pop("status"))
t("mpss enabled = anomaly, still forbidden", not r["errors"] and r["anomalies"] and len(r["conservative_forbidden"])==38)
r=mut(lambda f: node(f,"sp_region").update(status="disabled"))
t("disabled size pool allocates nothing, anomaly not error", not r["errors"] and r["counts"].get("DISABLED-NO-REG")==1)
r=mut(lambda f: f["reserved_nodes"].remove(node(f,"cdsp_eva_region")))
t("profile node absent = anomaly, proves nothing", not r["errors"] and any("absent" in a for a in r["anomalies"]))
r=mut(lambda f: node(f,"hyp_region").update(size=0x1000))
t("reg+size both = anomaly, fixed kept", not r["errors"] and any("both reg and size" in a for a in r["anomalies"]))
r=mut(lambda f: node(f,"hyp_region").update(status="okay"))
t("status okay accepted", not r["errors"] and not r["anomalies"])
# structural rejects
for name, fn in [
 ("unknown status", lambda f: node(f,"hyp_region").update(status="fail")),
 ("zero-size reg", lambda f: node(f,"hyp_region").update(reg=[{"base":4096,"size":0}])),
 ("u64 overflow reg", lambda f: node(f,"hyp_region").update(reg=[{"base":(1<<64)-4096,"size":8192}])),
 ("size zero", lambda f: node(f,"linux,cma").update(size=0)),
 ("size bool", lambda f: node(f,"linux,cma").update(size=True)),
 ("duplicate name", lambda f: f["reserved_nodes"].append(dict(node(f,"linux,cma"), index=99))),
 ("duplicate index", lambda f: f["reserved_nodes"].append({"index":0,"name":"synthetic_x","reg":[],"size":4096})),
 ("malformed memreserve", lambda f: f.update(memreserve=[{"base":-1,"size":4096}])),
 ("empty walk", lambda f: f.update(reserved_nodes=[])),
]:
    r=mut(fn); t(f"reject: {name}", r["verdict"]=="REJECT-STRUCTURAL" and r["errors"])
t("bare mapping input", classify({"reserved_nodes":[{"index":0,"name":"synthetic_pool","reg":[],"size":4096}]}, profile=False)["counts"]["DYNAMIC-SIZE-ONLY"]==1)
t("inert with alloc-ranges still inert", classify({"reserved_nodes":[{"index":0,"name":"synthetic_inert","reg":[],"alloc":[{"base":0,"size":4096}],"compatible0":"ramoops"}]}, profile=False)["counts"]["INERT-NO-REG-NO-SIZE"]==1)
t("parser+gate_mem anchors unchanged", all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in anchors.items()))
fails=[n for n,ok in R if not ok]
for n,ok in R: print(("PASS " if ok else "FAIL ")+n)
print(f"{len(R)-len(fails)}/{len(R)} PASS first_error={fails[0] if fails else 'none'}")
sys.exit(1 if fails else 0)
