import traceback
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.util import parse_fs_object_key
names = [n for n in dir(c_apfs) if 'dstream' in n.lower() or 'j_dstream' in n.lower()]
print('candidates:', names)
with open('/root/work-sys/141-22145-021.dmg', 'rb') as f:
    a = APFS(f)
    v, = a.volumes
    for k, b in v.cursor().walk():
        oid, tp = parse_fs_object_key(k)
        if int(tp) == 6:
            print('first tp6 oid', oid, 'value len', len(b), 'hex', b[:32].hex())
            for n in names:
                try:
                    d = getattr(c_apfs, n)(b)
                    print(n, '->', d)
                except Exception as e:
                    print(n, 'ERR', type(e).__name__, str(e)[:80])
            break
