import json
from dissect.apfs import APFS
from dissect.apfs import c_apfs
print('c_apfs names with EXT/DSTREAM:', [n for n in dir(c_apfs) if 'EXT' in n or 'DSTREAM' in n or 'INO' in n])
f = open('/root/work-sys/141-22145-021.dmg', 'rb')
v = APFS(f).volumes[0]
for oid in (211, 1095, 22):
    try:
        ino = v.inode(oid)
        xf = ino.xfields
        print('inode', oid, 'xfields type:', type(xf), 'keys:', list(xf.keys()) if hasattr(xf, 'keys') else xf)
        for k, val in (xf.items() if hasattr(xf, 'items') else []):
            print('   xf', k, type(val))
    except Exception as e:
        print('inode', oid, 'ERROR', type(e).__name__, e)
f.close()
