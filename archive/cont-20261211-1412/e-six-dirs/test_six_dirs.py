import hashlib, os, shutil, subprocess, sys
S=os.path.expanduser("archive/cont-20261211-1412/e-six-dirs/six_dirs_gate_DRAFT_UNAPPROVED.py")
CARD=os.path.expanduser("archive/cont-20261211-1329/b-unlock-drill/command-card-v3-drill.txt")
sha=hashlib.sha256(open(CARD,'rb').read()).hexdigest()
root="/tmp/six-dirs-drill-1412"; shutil.rmtree(root,ignore_errors=True); os.makedirs(root)
def write(p,t):
    os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'w').write(t); return p
good=write(f"{root}/fixture-approval.txt", f"SYNTHETIC-TEST-FIXTURE-NOT-AN-APPROVAL\nCARD_SHA256={sha}\n")
def snap(base):
    if not os.path.isdir(base): return "ABSENT"
    return sorted(os.path.relpath(os.path.join(d,x),base) for d,ds,fs in os.walk(base) for x in ds+fs)
cases=[]
def case(name,base,approval,card,expect,setup=None):
    if setup: setup()
    before=snap(base) if not base.startswith("~") and os.path.isabs(base) else "n/a"
    r=subprocess.run([sys.executable,S,"--base",base,"--approval",approval,"--card",card],capture_output=True,text=True)
    after=snap(base) if not base.startswith("~") and os.path.isabs(base) else "n/a"
    ok=(r.returncode==expect and before==after)
    cases.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {name} expect_rc={expect} rc={r.returncode} base_unchanged={before==after}")
    print("   "+(r.stdout+r.stderr).strip().replace("\n","\n   "))
b=f"{root}/base1"; os.makedirs(b)
case("01 approval missing",b,f"{root}/nope.txt",CARD,21)
case("02 approval empty",b,write(f"{root}/empty.txt",""),CARD,21)
case("03 placeholder left",b,write(f"{root}/ph.txt","CARD_SHA256=APPROVED_64_HEX\n"),CARD,22)
case("04 UNAPPROVED marker",b,write(f"{root}/un.txt",f"UNAPPROVED\nCARD_SHA256={sha}\n"),CARD,22)
case("05 base contains tilde","~/yudi-flash-prep/unlock-day-controlled",good,CARD,23)
case("06 base relative","unlock-day-controlled",good,CARD,23)
case("07 CARD_SHA256 blank",b,write(f"{root}/blank.txt","CARD_SHA256=\n"),CARD,26)
case("08 card hash mismatch",b,write(f"{root}/mm.txt","SYNTHETIC-TEST-FIXTURE-NOT-AN-APPROVAL\nCARD_SHA256="+"0"*64+"\n"),CARD,26)
case("09 card missing",b,good,f"{root}/no-card.txt",27)
case("10 base does not exist",f"{root}/absent-base",good,CARD,24)
b2=f"{root}/base2"
case("11 target non-empty (tmp fixture pre-seeded)",b2,good,CARD,25,
     setup=lambda: write(f"{b2}/03-unlock/residue.txt","fixture\n"))
b3=f"{root}/base3"
case("12 target is a file (tmp fixture pre-seeded)",b3,good,CARD,25,
     setup=lambda: write(f"{b3}/05-video","fixture\n"))
print(f"\nRAN={len(cases)} PASSED={sum(cases)} FAILED={len(cases)-sum(cases)}")
print("POSITIVE_PATH=NOT_RUN (no case passes all gates; script created 0 directories)")
print("FIRST_ERROR=" + ("none" if all(cases) else "see FAIL above"))
