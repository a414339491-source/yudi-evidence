import json,pathlib,sys
R=pathlib.Path.home()/"workspace/yudi-prep"; C=R/"cont-20261211-1432"; D=C/"raw-d"; O=C/"d-office"
n=ok=0; first=None
def ck(name,cond,detail=""):
    global n,ok,first; n+=1; ok+=bool(cond)
    if not cond and first is None: first=name
    print(("PASS" if cond else "FAIL"),name,detail)
repo=json.loads((D/"repo.json").read_text()); rc=json.loads((D/"repo-closing.json").read_text())
ck("repo private first+closing",repo["private"] and repo["visibility"]=="private" and rc["private"] and rc["visibility"]=="private")
pr=[json.loads(x) for x in (D/"pr2-comments-meta.jsonl").read_text().splitlines()]
ck("pr931 unique",len(pr)==931 and len({x['id'] for x in pr})==931)
ck("after 7612256051 zero",[x['id'] for x in pr if x['id']>7612256051]==[])
ck("last is waterline",pr[-1]['id']==7612256051 and pr[-1]['created_at']==pr[-1]['updated_at']=="2026-12-11T06:32:53Z")
ck("no edit after waterline",[x['id'] for x in pr if x['updated_at']>"2026-12-11T06:32:53Z"]==[])
m=json.loads((D/"pr2-meta.json").read_text()); mc=json.loads((D/"pr2-meta-closing.json").read_text())
ck("pr meta open931 head",m["state"]=="open" and m["comments"]==931 and m["head_sha"]=="b07fd70d83e5969202cf69d6f8c3e127f4453cc5" and m["commits"]==1 and m["review_comments"]==0)
ck("closing same",mc["comments"]==931 and mc["head_sha"]==m["head_sha"] and mc["updated_at"]=="2026-12-11T06:32:53Z")
ck("closing since only waterline",[json.loads(x)['id'] for x in (D/"closing-since.jsonl").read_text().splitlines()]==[7612256051])
ck("reviews0 reviewcomments0 commits1",(D/"pr2-reviews.jsonl").read_text()=="" and (D/"pr2-review-comments.jsonl").read_text()=="" and len((D/"pr2-commits.jsonl").read_text().splitlines())==1)
iss=[json.loads(x) for x in (D/"issue1-comments-meta.jsonl").read_text().splitlines()]
ck("issue1 7 last7456335064",len(iss)==7 and iss[-1]['id']==7456335064)
local=(O/"local-manifest.txt").read_text().strip().splitlines()
post=(O/"office-post.txt").read_text().splitlines()
dest=[x[5:] for x in post if x.startswith("DEST|")]
ck("dual hash 4/4 identical",local==dest,f"{len(local)}/{len(dest)}")
ck("boxes33 filledFalse",any(x.startswith("BOXES 33 FILLED False") for x in post))
ck("controlled40 old36",any("CONTROLLED files= 40 bytes= 306146" in x for x in post) and any("OLD_EXCL_NEW files= 36 bytes= 295123" in x for x in post))
old={x.split("|",1)[1] for x in post if x.startswith("OLD|")}
old20={x[5:] for x in (R/"cont-20261211-1419/c-office/office-old20.txt").read_text().splitlines() if x.startswith("FILE|")}
ck("old20 subset identical 20/20",len(old20)==20 and old20<=old)
man16=(R/"cont-20261211-1419/c-office/local-manifest.txt").read_text().strip().splitlines()
exp16={"unlock-proposals-20261211-1412-UNAPPROVED\\"+x.replace("/", "\\",1) if "/" in x.split("|")[0] else x for x in man16}
# replace all / in path part
exp16=set()
for x in man16:
    p,rest=x.split("|",1); exp16.add("unlock-proposals-20261211-1412-UNAPPROVED\\"+p.replace("/","\\")+"|"+rest)
ck("1412 16 subset identical 16/16",len(exp16)==16 and exp16<=old, f"missing={sorted(exp16-old)}")
ck("old =20+16",old==old20|exp16)
ck("drill14 unchanged count",any("DRILL files= 14 bytes= 36256" in x for x in post))
print(f"TOTAL {ok}/{n} first_error={first or 'none'}")
sys.exit(0 if ok==n else 1)
