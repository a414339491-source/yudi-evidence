#!/usr/bin/env python3
import sys,re,collections
sys.path.insert(0,'[REDACTED_PATH]')
from k2_syms import entries,symbols
# demangle-ish: extract length-prefixed identifiers from __ZN... 
def idents(s):
 out=[]; i=0
 while i<len(s):
  m=re.match(r'(\d+)',s[i:])
  if m:
   n=int(m.group(1)); j=i+len(m.group(1))
   if 0<n<=80 and j+n<=len(s) and re.match(r'[A-Za-z_]',s[j:j+1] or ' '):
    out.append(s[j:j+n]); i=j+n; continue
  i+=1
 return out
allc={}
for name,vm,fo in entries:
 ft,syms,cs=symbols(fo)
 classes=set()
 for s,t,v in syms:
  if 'gMetaClass' in s:
   ids=idents(s)
   if 'gMetaClass' in ids:
    idx=ids.index('gMetaClass')
    if idx>0: classes.add('::'.join(ids[:idx]))
 allc[name]=sorted(classes)
 print(f"{name}: {len(classes)} metaclasses")
import pickle
pickle.dump(allc,open('/tmp/k2-classes.pkl','wb'))
print('\n=== com.apple.kernel metaclasses (all) ===')
for c in allc['com.apple.kernel']: print(c)
