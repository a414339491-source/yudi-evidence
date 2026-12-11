import json
from collections import defaultdict
from dissect.apfs import APFS
data = json.load(open('/root/census-b1.json'))
fi_by_id = defaultdict(list)
for oid, itype, lba, hlen, hsize in data['file_info']: fi_by_id[oid].append((lba, hlen))
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}
f = open('/root/work-sys/141-22145-021.dmg', 'rb')
v = APFS(f).volumes[0]
def has_dstream(oid):
    ino = v.inode(oid)
    return any(getattr(k, 'name', '') == 'DSTREAM' for k in ino.xfields.keys())
def dstream_size(oid):
    ino = v.inode(oid)
    for k, val in ino.xfields.items():
        if getattr(k, 'name', '') == 'DSTREAM':
            d = val[0] if isinstance(val, tuple) else val
            return int(d.size) if hasattr(d, 'size') else int(d)
    return None
A9 = {o for o, x in decmpfs.items() if x[0] == 9}
B = {o for o in decmpfs if o not in fi_by_id and (o + 1) not in fi_by_id} & A9
b_ds = [o for o in sorted(B) if has_dstream(o)]
A9mB = sorted(A9 - B)
neigh = []
for o in A9mB:
    s = o + 1
    neigh.append({'codec9': o, 'stream': s, 'neighbor_dstream_size': dstream_size(s),
                  'records': len(fi_by_id.get(s, [])), 'coverage': sum(h * 4096 for _, h in fi_by_id.get(s, []))})
sizes_known = [n for n in neigh if n['neighbor_dstream_size'] is not None]
cover_ok = [n for n in sizes_known if n['coverage'] <= ((n['neighbor_dstream_size'] + 4095) // 4096) * 4096]
print(json.dumps({'B9': len(B), 'B9_with_dstream': len(b_ds), 'B9_with_dstream_list': b_ds,
                  'neighbors': len(neigh), 'neighbor_sizes_known': len(sizes_known),
                  'neighbor_coverage_within_padded_size': len(cover_ok),
                  'neighbor_sample': neigh[:4]}, indent=1))
f.close()
