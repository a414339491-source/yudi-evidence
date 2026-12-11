#!/usr/bin/env python3
"""Read-only FV/FFS enumeration driver.

Parser: ../recon/fdlib.py (the same existing parser that reproduced the
55-entry enumeration in the module reconciliation). Names: Guid.xref from
the same build (last entry wins, as in fv-enumeration.txt), falling back
to the FFS UI section name. Usage: enumerate_fd.py <fd> <Guid.xref>
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'recon'))
import fdlib

fd_path, xref_path = sys.argv[1], sys.argv[2]
xref = {}
for line in open(xref_path):
    parts = line.rstrip('\n').split(None, 1)
    if len(parts) == 2:
        xref[parts[0].lower()] = parts[1].strip()

fd = open(fd_path, 'rb').read()
top_info, top_files, inner, inner_info, inner_files = fdlib.get_inner_fv(fd)

def name_of(f):
    return xref.get(f['guid'].lower()) or f['name'] or ''

print(f"== FD top-level FV (FVMAIN_COMPACT): FvLength={top_info['fv_len']}")
for f in top_files:
    print(f"  {f['guid']} type={f['type_name']} size={f['size']} name={name_of(f)}")
c = Counter(f['type_name'] for f in top_files)
print(f"  TOTAL files={len(top_files)} by_type={dict(c)}")
print(f"== inner FVMAIN (uncompressed): FvLength={inner_info['fv_len']}")
for f in inner_files:
    print(f"  {f['guid']} type={f['type_name']} size={f['size']} name={name_of(f)}")
c = Counter(f['type_name'] for f in inner_files)
print(f"  TOTAL files={len(inner_files)} by_type={dict(c)}")
print(f"== GRAND TOTAL files={len(top_files) + len(inner_files)}")
