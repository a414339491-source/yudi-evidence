#!/usr/bin/env python3
# QEMU-only EXPERIMENT diagnostic ADT: only /chosen root-matching UUID text.
# No identity values printed. Original read-only.
import sys, hashlib, os
sys.path.insert(0, os.path.expanduser('archive/kernel-today-20261211/j-cpus'))
from adt_q1 import parse, ser, child, get, diff
SRC=os.path.expanduser('archive/kernel-today-20261211/j-cpus/kernel-q1-ctrr1-EXPERIMENT.adt')
OUT=os.path.expanduser('archive/kernel-today-20261211/v-data-root-diag/kernel-q1-ctrr1-data-root-DIAG-EXPERIMENT.adt')
OLD=b'[REDACTED]'
NEW=b'[REDACTED]'  # uppercase: mount-verify.log:198 / fsck transcript
b=open(SRC,'rb').read(); r,e=parse(b); assert e==len(b) and ser(r)==b
ch=child(r,'chosen'); rm=get(ch,'root-matching')
assert rm[1].count(OLD)==1 and get(ch,'boot-uuid')[1]==OLD+b'\0' and get(ch,'apfs-preboot-uuid')[1]==OLD+b'\0'
rm[1]=rm[1].replace(OLD,NEW)
n=ser(r); open(OUT,'wb').write(n)
r2,e2=parse(n); assert e2==len(n) and ser(r2)==n
changed=[i for i in range(min(len(b),len(n))) if b[i]!=n[i]]
# locate UUID fields in original bytes
offs=[]; s=0
while True:
    i=b.find(OLD,s)
    if i<0: break
    offs.append(i); s=i+1
print(f'original {len(b)} B sha256={hashlib.sha256(b).hexdigest()}')
print(f'diag     {len(n)} B sha256={hashlib.sha256(n).hexdigest()}')
print(f'old UUID occurrences in original at {offs} (root-matching, boot-uuid, apfs-preboot-uuid by structural readback)')
print(f'root-matching UUID field offsets {offs[0]}..{offs[0]+35} inclusive (36 chars)')
print(f'changed byte offsets ({len(changed)} of 36; identical chars incl. hyphens unchanged): {changed}')
print(f'all changed within root-matching UUID field: {all(offs[0]<=i<=offs[0]+35 for i in changed)}')
print(f'same length: {len(b)==len(n)}; bytes outside field identical: {b[:offs[0]]==n[:offs[0]] and b[offs[0]+36:]==n[offs[0]+36:]}')
ch2=child(r2,'chosen')
print('readback root-matching:', get(ch2,'root-matching')[1].decode())
print('readback boot-uuid unchanged:', get(ch2,'boot-uuid')[1]==OLD+b'\0', '; apfs-preboot-uuid unchanged:', get(ch2,'apfs-preboot-uuid')[1]==OLD+b'\0')
orig,_=parse(b)
print('structural diff (redacted):', diff(orig,r2))
