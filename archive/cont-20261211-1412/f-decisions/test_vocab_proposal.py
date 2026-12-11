#!/usr/bin/env python3
"""Synthetic tests for UNAPPROVED vocab proposal. Fixtures authorize nothing;
dates/thresholds are drill values, not recommendations. No device."""
import hashlib, os, subprocess, sys, tempfile
HERE=os.path.dirname(os.path.abspath(__file__)); G=os.path.join(HERE,"approval_format_gate_vocab_PROPOSAL-UNAPPROVED.py")
L=["0","1","BATTERY_READ","1-SWITCH","1B","1C","2","2-RETURN","SCOPE_PRE_ONLY","SCOPE_INCL_POST","OWNER_PRESENT"]
res=[]
def run(name,p,want,needle,drill=True):
 r=subprocess.run([sys.executable,G]+(["--drill-synthetic"] if drill else [])+[p],capture_output=True,text=True)
 ok=r.returncode==want and needle in r.stdout; res.append(ok)
 print("%s %s rc=%d :: %s"%("PASS" if ok else "FAIL",name,r.returncode,(r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]))
with tempfile.TemporaryDirectory() as t:
 blob=os.path.join(t,"card.bin"); open(blob,"wb").write(b"SYNTHETIC-CARD-0123456789")
 h=hashlib.sha256(open(blob,"rb").read()).hexdigest(); n=os.path.getsize(blob)
 def s(name,ticks=("1","SCOPE_PRE_ONLY"),omit=None,**over):
  head=dict(APPROVAL_ID="SYNTHETIC",TIERS="1",BATTERY_MIN_PERCENT="99",CARD_FULL_PATH=blob,CARD_BYTES=str(n),CARD_SHA256=h,VALID_FROM="2099-01-01T00:00+08:00",VALID_UNTIL="2099-01-02T00:00+08:00",MAX_SESSIONS="1",SCOPE_PRE_POST="PRE_ONLY",BATTERY_READ="NO")
  head.update(over)
  if omit: head.pop(omit)
  lines=["SYNTHETIC/UNAPPROVED DRILL SAMPLE"]+["%s=%s"%kv for kv in head.items()]+["[%s] %s"%("x" if x in ticks else "",x) for x in L]
  p=os.path.join(t,name+".txt"); open(p,"w").write("\n".join(lines)+"\n"); return p
 run("ok-pre-only",s("ok"),0,"not an approval")
 run("ok-pre-post-battery-yes",s("ok2",ticks=("1","BATTERY_READ","SCOPE_INCL_POST"),SCOPE_PRE_POST="PRE_AND_POST",BATTERY_READ="YES"),0,"not an approval")
 run("synthetic-refused-no-drill",s("ok3"),20,"refused",drill=False)
 run("scope-free-text",s("a",SCOPE_PRE_POST="pre"),33,"not in")
 run("scope-contradicts-box",s("b",SCOPE_PRE_POST="PRE_AND_POST"),33,"contradicts")
 run("battery-read-vocab",s("c",BATTERY_READ="maybe"),34,"YES|NO")
 run("battery-read-contradicts",s("d",BATTERY_READ="YES"),34,"contradicts")
 run("battery-read-missing",s("e",omit="BATTERY_READ"),23,"BATTERY_READ occurs 0")
 run("date-date-only",s("f",VALID_FROM="2099-01-01"),35,"YYYY")
 run("date-wrong-tz",s("g",VALID_UNTIL="2099-01-02T00:00+00:00"),35,"YYYY")
 run("date-invalid-calendar",s("h",VALID_FROM="2099-02-30T00:00+08:00"),35,"invalid")
 run("date-reversed",s("i",VALID_FROM="2099-01-03T00:00+08:00"),36,"before")
 run("date-equal",s("j",VALID_UNTIL="2099-01-01T00:00+08:00"),36,"before")
 run("max-sessions-zero-regress",s("k",MAX_SESSIONS="0"),23,"MAX_SESSIONS")
 run("empty-boxes-regress",s("l",ticks=()),21,"no checkbox")
 run("hash-mismatch-regress",s("m",CARD_SHA256="0"*64),32,"mismatch")
 run("tiers-2b-regress",s("n",TIERS="1,2B"),26,"unapproved")
print("TOTAL %d/%d"%(sum(res),len(res))); sys.exit(0 if all(res) else 1)
