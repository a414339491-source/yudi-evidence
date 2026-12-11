import json, struct
from collections import defaultdict
from dissect.apfs import APFS

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
BS = 4096
data = json.load(open('/root/census-b1.json'))
fi_by_oid = defaultdict(list)
for oid, itype, lba, hlen, hsize in data['file_info']:
    fi_by_oid[oid].append((lba, lba + hlen * BS))

fext = v.fext_tree
raw = defaultdict(list)
seen = set()
def fwalk(node, level):
    block = int(node.address)
    if block in seen: raise ValueError('repeat')
    seen.add(block)
    if level == 0:
        for idx in range(node.nkeys):
            key = fext._read_key(node, idx)
            val = fext._read_value(node, idx)
            pid, laddr = struct.unpack_from('<QQ', key, 0)
            lenflags, phys = struct.unpack_from('<QQ', val, 0)
            raw[pid].append((laddr, lenflags, phys))
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)

for oid in list(fi_by_oid)[:3]:
    union_end = max(e for _, e in fi_by_oid[oid])
    ext = sorted(raw.get(oid, []))
    print(f'fi id {oid}: union_end {union_end} | extents {len(ext)}')
    for laddr, lenflags, phys in ext[:4]:
        print(f'   laddr {laddr} lenflags 0x{lenflags:016x} low56 {lenflags & 0x00FFFFFFFFFFFFFF} phys {phys}')
f.close()
