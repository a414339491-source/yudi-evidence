import collections, sys
from dissect.apfs import APFS
from dissect.apfs.cursor import Cursor
from dissect.apfs.util import parse_fs_object_key
for path in sys.argv[1:]:
    with open(path, 'rb') as f:
        a = APFS(f)
        v, = a.volumes
        c = collections.Counter()
        total = 0
        for k, b in v.cursor().walk():
            oid, tp = parse_fs_object_key(k)
            c[int(tp)] += 1
            total += 1
        nfext = sum(1 for _ in Cursor(v.fext_tree).walk())
        print(path.split('/')[-1], 'fsroot_total', total, 'by_type', dict(sorted(c.items())), 'fext_entries', nfext)
