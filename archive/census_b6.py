import json, struct
from collections import defaultdict
from dissect.apfs import APFS
from dissect.apfs.objects.btree_node import BTreeNode

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
BS = 4096
tree = v.root_tree
root_oid = v.object.apfs_root_tree_oid

# walk fsroot leaves: inode private_id per oid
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
print('inode records:', len(priv))

# fext extents
fext = v.fext_tree
extents = defaultdict(list)
seen2 = set()
def fwalk(node, level):
    block = int(node.address)
    if block in seen2: raise ValueError('repeat fext')
    seen2.add(block)
    if level == 0:
        for idx in range(node.nkeys):
            key = fext._read_key(node, idx)
            val = fext._read_value(node, idx)
            pid, laddr = struct.unpack_from('<QQ', key, 0)
            lenflags, phys = struct.unpack_from('<QQ', val, 0)
            extents[pid].append((laddr, laddr + (lenflags & 0x00FFFFFFFFFFFFFF) * BS))
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)

data = json.load(open('/root/census-b1.json'))
file_info = [tuple(x) for x in data['file_info']]
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}
fi_by_oid = defaultdict(list)
for oid, itype, lba, hlen, hsize in file_info:
    fi_by_oid[oid].append((lba, lba + hlen * BS))

def union(iv):
    out = []
    for s, e in sorted(iv):
        if out and s <= out[-1][1]: out[-1][1] = max(out[-1][1], e)
        else: out.append([s, e])
    return out

def hole_bytes(union_iv, ext_iv):
    ext = union(ext_iv)
    total = 0; j = 0
    for s, e in union_iv:
        cur = s
        while j < len(ext) and ext[j][1] <= cur: j += 1
        k = j
        while k < len(ext) and ext[k][0] < e:
            if ext[k][0] > cur: total += min(ext[k][0], e) - cur
            cur = max(cur, ext[k][1])
            if cur >= e: break
            k += 1
        if cur < e: total += e - cur
    return total

fi_oids = set(fi_by_oid)
print('FILE_INFO oids without inode record:', len(fi_oids - set(priv)))
print('private_id != oid among FILE_INFO files:', sum(1 for o in fi_oids if o in priv and priv[o] != o))
tot_stored = sum(sum(e - s for s, e in extents.get(priv.get(o, o), [])) for o in fi_oids)
tot_hole = sum(hole_bytes(union(iv), extents.get(priv.get(o, o), [])) for o, iv in fi_by_oid.items())
print('FILE_INFO set stored bytes:', tot_stored, '| hole (covered, no extent) bytes:', tot_hole)

for algo in (14, 9):
    oids = [o for o, x in decmpfs.items() if x[0] == algo]
    stored = sum(sum(e - s for s, e in extents.get(priv.get(o, o), [])) for o in oids)
    print(f'algo {algo}: files {len(oids)} | uncompressed_total {sum(decmpfs[o][1] for o in oids)} | stored(extents) {stored} | with_extents {sum(1 for o in oids if extents.get(priv.get(o, o)))} | no_inode_record {sum(1 for o in oids if o not in priv)}')
f.close()
