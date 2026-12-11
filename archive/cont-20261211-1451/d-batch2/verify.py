import pathlib,json,re,os
base=pathlib.Path.home()/"workspace/yudi-prep/cont-20261211-1451"
b=(base/"b-unlock-final/office-raw.txt").read_text()
d=(base/"d-batch2/office-raw.txt").read_text()
def parse(t,tag):
 r={}
 for l in t.splitlines():
  p=l.split("|")
  if len(p)>=5 and p[0]=="FILE" and p[1]==tag:
   name=json.loads(p[2]) if p[2].startswith('"') else p[2]
   r[name]=(int(p[3]),p[4])
 return r
toolsB=parse(b,"TOOLS"); t8=parse(d,"TOOLS8"); fb=parse(d,"FIRSTBOOT9"); pl=parse(d,"PARTLAYOUT"); tg=parse(d,"TGZLIST")
print("counts tools8",len(t8),"firstboot9",len(fb),"partlayout",len(pl),"tgzlist",len(tg),"total",len(t8)+len(fb)+len(pl)+len(tg))
print("tools8_vs_B_identical",sum(toolsB.get(k)==v for k,v in t8.items()),"/",len(t8),"drift",[k for k,v in t8.items() if toolsB.get(k)!=v])
print("bytes",sum(v[0] for v in t8.values()),sum(v[0] for v in fb.values()),sum(v[0] for v in pl.values()),sum(v[0] for v in tg.values()))
# local same-name search under yudi-prep only
names=set(t8)|set(fb)|set(pl)|set(tg); hits={}
for a,ds,xs in os.walk(pathlib.Path.home()/"workspace/yudi-prep"):
 for x in xs:
  if x in names: hits.setdefault(x,[]).append(os.path.join(a,x))
print("local_yudi_prep_samename",{k:len(v) for k,v in hits.items()})
for k,v in hits.items(): print(" LOCAL",k,v[:3])
# registry draft
roots={"TOOLS8":r"[REDACTED_PATH]","FIRSTBOOT9":r"[REDACTED_PATH]","PARTLAYOUT":r"[REDACTED_PATH]","TGZLIST":r"[REDACTED_PATH]"}
lines=["yudi 登记外件补登记草案 UNAPPROVED (2026-12-11, office read-only hash, DO NOT REPLACE / DO NOT EXECUTE)",
"状态: UNAPPROVED 草案; 仅补字节+SHA-256 登记, 不替换在用件, 不批准选用/执行, 不改 30项/正式账。",
"来源: 专机 [REDACTED] 2026-12-11T14:55:45+08:00 只读哈希 (d-batch2/office-raw.txt); tools8 与 B 14:52 raw 比对见报告。",
"tag|root|name|bytes|sha256"]
for tag,m in [("TOOLS8",t8),("FIRSTBOOT9",fb),("PARTLAYOUT",pl),("TGZLIST",tg)]:
 for k in sorted(m): lines.append(f"{tag}|{roots[tag]}|{k}|{m[k][0]}|{m[k][1]}")
(base/"d-batch2/registry-addendum-UNAPPROVED.txt").write_text("\n".join(lines)+"\n")
print("registry_rows",len(lines)-4)
