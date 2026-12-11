import sys,re
sys.path.insert(0,"[REDACTED_PATH]")
from fdt import *
vb=open("[REDACTED_PATH]","rb").read()
n=parse(vb[22443540:22443540+480776]); ph=phmap(n)
for p,pr in n.items():
 if b'cmd-db' in pr.get('compatible',b'') or 'cmd_db' in p or '80860000' in p: show(n,ph,p)
# xo / cxo rpmhclk ids? rpmhclk node children
for p in n:
 if p.startswith('/soc/rsc@17a00000/qcom,rpmhclk'): print(p)
