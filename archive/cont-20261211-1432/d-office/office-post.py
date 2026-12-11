import os, hashlib, re, datetime
print("TIME", datetime.datetime.now().astimezone().isoformat())
root=r"[REDACTED_PATH]"
dest=os.path.join(root,"decisions-onepage-20261211-1432-UNAPPROVED")
def files(r): return sorted(os.path.join(a,x) for a,_,xs in os.walk(r) for x in xs)
for p in files(dest):
    b=open(p,'rb').read()
    print(f"DEST|{os.path.relpath(p,dest)}|{len(b)}|{hashlib.sha256(b).hexdigest()}")
t=open(os.path.join(dest,"decisions-onepage-recommended-UNAPPROVED.txt"),encoding='utf-8').read()
print("BOXES",t.count('[]'),"FILLED",bool(re.search(r'\[[xXvV]\]|[☑✓✔■]',t)),"UNAPPROVED",t.count('UNAPPROVED'),"LINES",len(t.splitlines()))
allf=files(root); old=[p for p in allf if not p.startswith(dest+os.sep)]
print("CONTROLLED files=",len(allf),"bytes=",sum(os.path.getsize(p) for p in allf))
print("OLD_EXCL_NEW files=",len(old),"bytes=",sum(os.path.getsize(p) for p in old))
for p in old:
    b=open(p,'rb').read()
    print(f"OLD|{os.path.relpath(p,root)}|{len(b)}|{hashlib.sha256(b).hexdigest()}")
dr=r"[REDACTED_PATH]"; f=files(dr)
print("DRILL files=",len(f),"bytes=",sum(os.path.getsize(p) for p in f))
print("PYCACHE_IN_DEST", os.path.exists(os.path.join(dest,'__pycache__')))
