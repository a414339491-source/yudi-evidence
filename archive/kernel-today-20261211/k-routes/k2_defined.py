#!/usr/bin/env python3
import sys,re,pickle
sys.path.insert(0,'[REDACTED_PATH]')
from k2_syms import entries,symbols
def idents(s):
 out=[];i=0
 while i<len(s):
  m=re.match(r'(\d+)',s[i:])
  if m:
   n=int(m.group(1));j=i+len(m.group(1))
   if 0<n<=80 and j+n<=len(s) and re.match(r'[A-Za-z_]',s[j:j+1] or ' '):
    out.append(s[j:j+n]);i=j+n;continue
  i+=1
 return out
allc={}
for name,vm,fo in entries:
 ft,syms,cs=symbols(fo); defined=set(); refs=set()
 for s,t,v in syms:
  if 'gMetaClass' in s:
   ids=idents(s)
   if 'gMetaClass' in ids and ids.index('gMetaClass')>0:
    c='::'.join(ids[:ids.index('gMetaClass')])
    (defined if (t&0x0e)==0x0e and v else refs).add(c)
 allc[name]=(sorted(defined),sorted(refs-defined))
 print(name,'defined',len(defined))
pickle.dump(allc,open('/tmp/k2-defined.pkl','wb'))
