"""Self-written offline checker for sequences.py. Pure data checks:
producer-before-consumer, no cycles/dupes, gate invariants, and mutants
that must fail. Proves the diagrams' logic only; zero hardware."""
import sys
from sequences import SCHEME1, SCHEME1_BOOL_ONLY, SCHEME2, STRICT_TERMINAL, FAILURE

def errors(seq, scheme):
    e, seen, pos = [], {}, {}
    for i, (sid, prod, cons, req, _n) in enumerate(seq):
        if sid in seen: e.append(f"dupe {sid}")
        for r in req:
            if r not in seen: e.append(f"{sid} consumes unproduced/later {r}")
        seen[sid] = (prod, cons, req); pos[sid] = i
    def before(a, b):
        if a not in pos or b not in pos or pos[a] >= pos[b]:
            e.append(f"order {a} !< {b}")
    def needs(sid, r):
        # transitive requirement
        stack, got = [sid], set()
        while stack:
            x = stack.pop()
            for y in seen.get(x, (0,0,()))[2]:
                if y not in got: got.add(y); stack.append(y)
        if r not in got: e.append(f"{sid} does not (transitively) require {r}")
    # No MMIO read before access safety; no programming before plan+power;
    # translation proof only from DMA probe; nothing published/read early.
    for a, b in [("access_safety","idr_stable"), ("review_rescope","clocks_power_on"),
                 ("clocks_power_on","plan"), ("plan","program_smmu"),
                 ("program_smmu","readback_static"), ("readback_static","bringup"),
                 ("bringup","dma_probe"), ("dma_probe","handover_proven"),
                 ("handover_proven","publish"), ("descriptors_capacity","publish"),
                 ("publish","window_read"), ("static_description","bringup")]:
        before(a, b)
    needs("clocks_power_on", "review_rescope")
    needs("handover_proven", "dma_probe")
    needs("publish", "handover_proven"); needs("window_read", "publish")
    needs("program_smmu", "clocks_power_on"); needs("bringup", "hw_prereqs")
    if "tcu_direct_status" in seen: e.append("v1 claims TCU direct status")
    if seen.get("clocks_power_on", (0,0,()))[2].count("dma_probe"):
        e.append("power flag circularly requires DMA probe")
    # Epoch binding: capacity/publish must descend from the proved epoch.
    # Scheme 1 changes hands (PROBE -> ADAPTER/HW), so it additionally
    # needs an explicit token+adoption; a bool is not an epoch.
    if scheme == 1:
        needs("descriptors_capacity", "epoch_token")
        needs("descriptors_capacity", "adopt_handle")
    if scheme == 2:
        needs("descriptors_capacity", "handover_proven")
        if "epoch_token" in seen: e.append("scheme2 should need no handoff token")
    return e

def drop(seq, sid):  # remove step and references to it
    return [(s,p,c,tuple(r for r in req if r != sid),n)
            for (s,p,c,req,n) in seq if s != sid]
def unrequire(seq, sid, r):
    return [(s,p,c,tuple(x for x in req if not (s==sid and x==r)),n)
            for (s,p,c,req,n) in seq]
def swap(seq, a, b):
    s = list(seq); i = [x[0] for x in s].index(a); j = [x[0] for x in s].index(b)
    s[i], s[j] = s[j], s[i]; return s

cases = []
def case(name, ok): cases.append((name, bool(ok)))

case("scheme1 honest form clean", errors(SCHEME1, 1) == [])
case("scheme2 clean", errors(SCHEME2, 2) == [])
case("scheme1 bool-only FAILS epoch binding", errors(SCHEME1_BOOL_ONLY, 1) != [])
case("strict terminal has no v1 producer",
     STRICT_TERMINAL[1][1] == "NOBODY_V1")
for name, seq, sch in [("s1", SCHEME1, 1), ("s2", SCHEME2, 2)]:
    for sid in ["review_rescope","access_safety","clocks_power_on","plan",
                "readback_static","hw_prereqs","dma_probe","handover_proven",
                "descriptors_capacity","publish"]:
        case(f"{name} mutant drop {sid} fails", errors(drop(seq, sid), sch) != [])
    case(f"{name} mutant publish before probe fails",
         errors(swap(seq, "dma_probe", "publish"), sch) != [])
    case(f"{name} mutant window read before publish fails",
         errors(swap(seq, "publish", "window_read"), sch) != [])
    case(f"{name} mutant program without plan req fails",
         errors(unrequire(seq, "program_smmu", "plan"), sch) != [])
    case(f"{name} mutant proven without probe req fails",
         errors(unrequire(seq, "handover_proven", "dma_probe"), sch) != [])
    case(f"{name} no TCU step", "tcu_direct_status" not in [s[0] for s in seq])
    case(f"{name} producers all named", all(s[1] and s[2] for s in seq))
case("s1 mutant drop epoch_token fails", errors(drop(SCHEME1,"epoch_token"),1) != [])
case("s1 mutant drop adopt_handle fails", errors(drop(SCHEME1,"adopt_handle"),1) != [])
case("failure rules cover probe timeout+retry",
     "dma_probe_timeout" in FAILURE and "retry" in FAILURE)
case("s1 longer than s2 by handoff steps", len(SCHEME1) == len(SCHEME2) + 2)

bad = [n for n, ok in cases if not ok]
for n, ok in cases: print(("PASS " if ok else "FAIL ") + n)
print(f"{len(cases)-len(bad)}/{len(cases)} passed; scheme1 steps={len(SCHEME1)} "
      f"scheme2 steps={len(SCHEME2)} bool-only errors={errors(SCHEME1_BOOL_ONLY,1)}")
sys.exit(1 if bad else 0)
