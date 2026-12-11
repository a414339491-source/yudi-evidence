#!/usr/bin/env python3
import sys,re
sys.path.insert(0,'[REDACTED_PATH]')
from k2_syms import entries,symbols
pats=sys.argv[1:]
for name,vm,fo in entries:
 ft,syms,cs=symbols(fo)
 hits=[s for s,t,v in syms if any(re.search(p,s,re.I) for p in pats)]
 if hits:
  print(f"\n== {name} {len(hits)}")
  for h in sorted(set(hits)): print(h)
