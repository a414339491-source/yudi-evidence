import json, struct
from collections import defaultdict, Counter
from dissect.apfs import APFS
from dissect.apfs.objects.btree_node import BTreeNode

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
BS = 4096
tree = v.root_tree
root_oid = v.object.apfs_root_tree_oid

priv = {}
def leaf(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        if len(key) < 8: continue
        hdr = struct.unpack_from('<Q', key, 0)[0]
        if hdr >> 60 == 3:
            val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
            if len(val) >= 16:
                priv[hdr & 0x0FFFFFFFFFFFFFFF] = struct.unpack_from('<Q', val, 8)[0]
seen = set()
def walk(node, level):
    block = int(node.address)
    if block in seen: raise ValueError('repeat')
    seen.add(block)
    if level == 0: leaf(node); return
    for idx in range(node.nkeys):
        vrec = tree._read_value(node, idx)
        rel = struct.unpack_from('<Q', vrec)[0]
        walk(BTreeNode.from_address(disk, v.omap.lookup(root_oid + rel, v.xid)), level - 1)
walk(tree.root, tree.root.level)

data = json.load(open('/root/census-b1.json'))
fi_union_end = {}
fi_count = Counter()
for oid, itype, lba, hlen, hsize in data['file_info']:
    fi_count[oid] += 1
    fi_union_end[oid] = max(fi_union_end.get(oid, 0), lba + hlen * BS)
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}

def rounded(n): return ((n + BS - 1) // BS) * BS
rules = Counter()
unexplained = []
for o, (algo, usize, _, _) in decmpfs.items():
    cands = {'oid': o, 'oid+1': o + 1, 'priv': priv.get(o), 'priv+1': (priv.get(o) + 1) if o in priv else None}
    hit = None
    for name, sid in cands.items():
        if sid is not None and fi_union_end.get(sid) == rounded(usize):
            hit = name; break
    if hit: rules[hit] += 1
    else: unexplained.append(o)
print('pairing rule hits:', dict(rules), '| unexplained compressed:', len(unexplained))
print('priv == oid count:', sum(1 for o, p in priv.items() if p == o), '| priv == oid+1:', sum(1 for o, p in priv.items() if p == o + 1), '| other:', sum(1 for o, p in priv.items() if p not in (o, o + 1)))
f.close()
