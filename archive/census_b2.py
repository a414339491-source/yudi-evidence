import json, struct
from collections import Counter, defaultdict
from dissect.apfs import APFS

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]

data = json.load(open('/root/census-b1.json'))
file_info = [tuple(x) for x in data['file_info']]
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}

# diagnostic on one compressed inode
ino = v.inode(21)
print('inode attrs:', [x for x in dir(ino) if not x.startswith('_')])
print('inode:', ino)
try:
    print('private_id:', ino.private_id)
except Exception as e:
    print('private_id err:', e)
try:
    ds = ino.data_stream
    print('data_stream:', ds, [x for x in dir(ds) if not x.startswith('_')] if ds else None)
    if ds: print('ds size/alloc:', ds.size, getattr(ds, 'alloced_size', None))
except Exception as e:
    print('ds err:', e)
f.close()
