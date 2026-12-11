import subprocess,json,pathlib
R=pathlib.Path.home()/"workspace/yudi-prep/cont-20261211-1451/d-batch2/raw"
def api(p,paginate=False):
 c=["gh","api",p]+(["--paginate","--slurp"] if paginate else [])
 o=subprocess.run(c,capture_output=True,text=True,timeout=120)
 if o.returncode: raise SystemExit(f"gh fail {p} rc={o.returncode} {o.stderr[:500]}")
 return json.loads(o.stdout)
repo=api("repos/a414339491-source/yudi-handoff")
keep={k:repo.get(k) for k in ("full_name","private","visibility","default_branch","updated_at")}
print("REPO",keep)
if not (keep["private"] is True and keep["visibility"]=="private"): raise SystemExit("NOT PRIVATE STOP")
(R/"repo.json").write_text(json.dumps(keep,ensure_ascii=False,indent=1))
pr=api("repos/a414339491-source/yudi-handoff/pulls/2")
meta={k:pr.get(k) for k in ("number","state","comments","commits","updated_at","review_comments")}
meta["head"]=pr["head"]["sha"]; meta["body_len"]=len(pr.get("body") or "")
print("PR2",meta); (R/"pr2-meta.json").write_text(json.dumps(meta,indent=1))
for name,path in [("pr2","repos/a414339491-source/yudi-handoff/issues/2/comments?per_page=100"),("issue1","repos/a414339491-source/yudi-handoff/issues/1/comments?per_page=100")]:
 pages=api(path,paginate=True); items=[x for p in pages for x in p]
 lines=[]
 for x in items:
  m={"id":x["id"],"user":x["user"]["login"],"created_at":x["created_at"],"updated_at":x["updated_at"],"body_len":len(x.get("body") or "")}
  lines.append(json.dumps(m,ensure_ascii=False))
 (R/f"{name}-comments.jsonl").write_text("\n".join(lines)+"\n")
 print(name,"count",len(items),"unique",len({x['id'] for x in items}),"last",items[-1]["id"] if items else None,items[-1]["created_at"] if items else "")
 if name=="pr2":
  wm=7612625635
  new=[x for x in items if x["id"]>wm]
  # also check waterline exists and edits after its created? report edited old after wm time
  w=[x for x in items if x["id"]==wm]
  print("WATERLINE", [(x["id"],x["created_at"],x["updated_at"],len(x.get("body") or "")) for x in w])
  wt=w[0]["created_at"] if w else ""
  edited=[x["id"] for x in items if x["id"]<=wm and x["updated_at"]>wt]
  print("NEW_AFTER",len(new),[x["id"] for x in new],"OLD_EDITED_AFTER_WM",edited)
  with open(R/"pr2-new.txt","w") as f:
   for x in new:
    f.write(f"=== {x['id']} {x['user']['login']} {x['created_at']} updated={x['updated_at']} len={len(x.get('body') or '')}\n{x.get('body') or ''}\n")
reviews=api("repos/a414339491-source/yudi-handoff/pulls/2/reviews?per_page=100")
print("REVIEWS",len(reviews))
# recheck private end
repo2=api("repos/a414339491-source/yudi-handoff"); print("REPO_END private",repo2["private"],repo2["visibility"])
