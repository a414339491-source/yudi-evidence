import json,pathlib,sys
R=pathlib.Path.home()/"workspace/yudi-prep"; C=R/"cont-20261211-1446"; D=C/"raw-e"; O=C/"e-office"
n=ok=0; first=None
def ck(name,cond,detail=""):
    global n,ok,first; n+=1; ok+=bool(cond)
    if not cond and first is None: first=name
    print(("PASS" if cond else "FAIL"),name,detail)
repo=json.loads((D/"repo.json").read_text()); rc=json.loads((D/"repo-closing.json").read_text())
ck("repo private first+closing",repo["private"] and repo["visibility"]=="private" and rc["private"] and rc["visibility"]=="private")
pr=[json.loads(x) for x in (D/"pr2-comments.jsonl").read_text().splitlines()]
ck("pr935 unique",len(pr)==935 and len({x['id'] for x in pr})==935)
ck("after 7612536368 zero",[x['id'] for x in pr if x['id']>7612536368]==[])
ck("last waterline unedited",pr[-1]['id']==7612536368 and pr[-1]['created_at']==pr[-1]['updated_at']=="2026-12-11T06:46:57Z" and pr[-1]['body_len']==280)
ck("no edit after waterline time",[x['id'] for x in pr if x['updated_at']>"2026-12-11T06:46:57Z"]==[])
m=json.loads((D/"pr2-meta.json").read_text()); mc=json.loads((D/"pr2-meta-closing.json").read_text())
ck("pr meta",m["state"]=="open" and m["comments"]==935 and m["head"]=="b07fd70d83e5969202cf69d6f8c3e127f4453cc5" and m["commits"]==1 and m["body_len"]==84)
ck("closing same",mc==m)
ck("closing since only waterline",[json.loads(x)['id'] for x in (D/"closing-since.jsonl").read_text().splitlines()]==[7612536368])
ck("reviews0 rc0 commits1",(D/"pr2-reviews.jsonl").read_text()=="" and (D/"pr2-review-comments.jsonl").read_text()=="" and len((D/"pr2-commits.jsonl").read_text().splitlines())==1)
iss=[json.loads(x) for x in (D/"issue1-comments-meta.jsonl").read_text().splitlines()]
ck("issue1 7 last7456335064",len(iss)==7 and iss[-1]['id']==7456335064)
local=(O/"local-manifest.txt").read_text().strip().splitlines()
post=(O/"office-post.txt").read_text().splitlines(); pre=(O/"office-pre.txt").read_text()
dest=[x[5:] for x in post if x.startswith("DEST|")]
ck("dual hash 5/5 identical",local==dest,f"{len(local)}/{len(dest)} bytes={sum(int(x.split('|')[1]) for x in local)}")
ck("dest absent pre heavy0","exists= False" in pre and "'claude.exe': 0" in pre and "'node.exe': 0" in pre and "'pytest.exe': 0" in pre)
ck("boxes28 filledFalse battery blank",any(x.startswith("BOXES 28 FILLED False") and "BATTERY_BLANK True" in x for x in post))
ck("controlled45 old40",any("CONTROLLED files= 45 bytes= 324080" in x for x in post) and any("OLD_EXCL_NEW files= 40 bytes= 306146" in x for x in post))
old={x[4:] for x in post if x.startswith("OLD|")}
prev=(R/"cont-20261211-1432/d-office/office-post.txt").read_text().splitlines()
exp={x[4:] for x in prev if x.startswith("OLD|")} | {"decisions-onepage-20261211-1432-UNAPPROVED\\"+x[5:] for x in prev if x.startswith("DEST|")}
ck("old40 = 1432 old36+onepage4 identical",len(exp)==40 and old==exp,f"missing={sorted(exp-old)} extra={sorted(old-exp)}")
# spot named subsets
ck("1412 proposals16 in old",sum(1 for x in old if x.startswith("unlock-proposals-20261211-1412-UNAPPROVED\\"))==16)
ck("onepage4 in old",sum(1 for x in old if x.startswith("decisions-onepage-20261211-1432-UNAPPROVED\\"))==4)
ck("drill14 unchanged",any("DRILL files= 14 bytes= 36256" in x for x in post))
ck("no pycache six absent",any(x=="PYCACHE_IN_DEST False" for x in post) and any(x.startswith("SIX_DIRECT") and ": [" not in x.replace(": []","") for x in post))
print(f"TOTAL {ok}/{n} first_error={first or 'none'}")
sys.exit(0 if ok==n else 1)
