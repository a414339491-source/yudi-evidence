import csv, json, hashlib, pathlib, sys
base=pathlib.Path(__file__).parent
home=pathlib.Path.home()
fails=[]; n=0
def ck(name, cond):
    global n; n+=1
    print(("PASS " if cond else "FAIL ")+name)
    if not cond: fails.append(name)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def jsonl(p): return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
repo=json.loads((base/"raw/repo.json").read_text())
ck("repo private", repo["private"] is True and repo["visibility"]=="private" and repo["full_name"]=="a414339491-source/yudi-handoff")
pr=jsonl(base/"raw/pr2-comments-meta.jsonl"); iss=jsonl(base/"raw/issue1-comments-meta.jsonl")
ck("pr2 922 unique ascending", len(pr)==922 and len({x['id'] for x in pr})==922 and [x['id'] for x in pr]==sorted(x['id'] for x in pr))
ck("pr2 max 7611871420", max(x['id'] for x in pr)==7611871420)
ck("pr2 after watermark 0", [x['id'] for x in pr if x['id']>7611871420]==[])
ck("pr2 no edits after 2026-12-11T06:12:30Z", all(x['updated_at']<="2026-12-11T06:12:30Z" for x in pr))
ck("watermark created=updated", [x for x in pr if x['id']==7611871420][0]['created_at']==[x for x in pr if x['id']==7611871420][0]['updated_at']=="2026-12-11T06:12:30Z")
ck("issue1 7 max 7456335064", len(iss)==7 and max(x['id'] for x in iss)==7456335064)
pm=json.loads((base/"raw/pr2-meta.json").read_text()); im=json.loads((base/"raw/issue1-meta.json").read_text())
ck("pr2 meta 922/1/0 open", (pm['comments'],pm['commits'],pm['review_comments'],pm['state'],pm['body_bytes'])==(922,1,0,'open',186))
ck("pr2 head/base unchanged", pm['head_sha']=="b07fd70d83e5969202cf69d6f8c3e127f4453cc5" and pm['base_sha']=="e2351d989b9df6056140990cb46e212d4755e064")
ck("issue1 meta", (im['comments'],im['state'],im['body_bytes'],im['updated_at'])==(7,'open',1063,'2026-12-06T11:05:16Z'))
ck("commits1 reviews0 reviewcomments0", len(jsonl(base/"raw/pr2-commits.jsonl"))==1 and len(jsonl(base/"raw/pr2-reviews.jsonl"))==0 and len(jsonl(base/"raw/pr2-review-comments.jsonl"))==0)
a=home/"workspace/yudi-prep/cont-20261211-1412/a-pr/report.txt"
ck("A1412 6788B hash", a.stat().st_size==6788 and sha(a)=="9c221bd24f483f2f98bfa5f9d09c49756c7eafc760eb5c2d2a38dc68ec013040")
old_a=home/"workspace/yudi-prep/cont-20261211-1406/a-pr-report.txt"
ck("A1406 hash", sha(old_a)=="ab42fab875b7675ccb6c897ff85b68c998dbb73c2294e22ba7bb6e2bb77f55c5")
old_tsv=home/"workspace/yudi-prep/cont-20261211-1406/b-gates11/gates11-sources.tsv"
ck("B tsv hash", sha(old_tsv)=="0264c76b387dbc4b62c94ee4dcd1aebade986d3f4a0474162d4d9a9d290dcf43")
with old_tsv.open() as f: old=list(csv.DictReader(f,delimiter='\t'))
with (base/"gates11-8plus3-reconciliation.tsv").open() as f: rows=list(csv.DictReader(f,delimiter='\t'))
ck("table 11 rows", len(rows)==11)
ck("gate names/order = B in-case", [(r['no'],r['gate']) for r in rows]==[(r['no'],r['gate']) for r in old])
eight=[r['no'] for r in rows if r['归类_8或3'].startswith('同次')]
three=[r['no'] for r in rows if r['归类_8或3'].startswith('真实')]
ck("8 set 02,03,06,07,08,09,10,11", eight==['02','03','06','07','08','09','10','11'])
ck("3 set 01,04,05", three==['01','04','05'])
ck("0 locked-source / 0 pass wording status all missing", all(r['现状_在案'].startswith('缺') for r in rows))
ck("07-10 pending decision", all('兼待裁定' in r['归类_8或3'] for r in rows[6:10]))
ck("input1 direct only 01", [r['no'] for r in rows if '①' in r['三件优先输入映射']]==['01'])
ck("input2 mapped 02,03,04,05,06,11", [r['no'] for r in rows if '②' in r['三件优先输入映射']]==['02','03','04','05','06','11'])
ck("input3 mapped 02,04,05,07,08,09,10", [r['no'] for r in rows if '③' in r['三件优先输入映射']]==['02','04','05','07','08','09','10'])
ck("no new evidence 11/11", all(r['本线新证据']=='无' for r in rows))
ck("do not rerun 11/11", all(r['当前重跑决定']=='不重跑' for r in rows))
ck("every row trigger+boundary nonempty", all(r['将来只许重跑本门的触发证据'] and r['前置与STOP边界'] for r in rows))
ck("B check 51/51 in-case", "summary ran=51 pass=51 fail=0" in (home/"workspace/yudi-prep/cont-20261211-1406/b-gates11/check-output.txt").read_text())
print(f"summary ran={n} pass={n-len(fails)} fail={len(fails)} eight={len(eight)} three={len(three)} pr2={len(pr)} issue1={len(iss)} after_watermark=0 rerun_now=0")
sys.exit(1 if fails else 0)
