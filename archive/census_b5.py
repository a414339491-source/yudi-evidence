import json, struct
from collections import defaultdict
from dissect.apfs import APFS

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
BS = 4096

data = json.load(open('/root/census-b1.json'))
file_info = [tuple(x) for x in data['file_info']]
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}
fi_by_oid = defaultdict(list)
for oid, itype, lba, hlen, hsize in file_info:
    fi_by_oid[oid].append((lba, lba + hlen * BS))

# fext extents per private_id
fext = v.fext_tree
extents = defaultdict(list)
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
            extents[pid].append((laddr, laddr + (lenflags & 0x00FFFFFFFFFFFFFF) * BS))
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)

def union(intervals):
    iv = sorted(intervals)
    out = []
    for s, e in iv:
        if out and s <= out[-1][1]: out[-1][1] = max(out[-1][1], e)
        else: out.append([s, e])
    return out

def covered_minus(union_iv, ext_iv):
    # bytes in union_iv not covered by ext_iv
    ext = union(ext_iv)
    total = 0
    j = 0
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

tot_stored = 0; tot_hole = 0; priv_mismatch = 0
for oid, iv in fi_by_oid.items():
    ino = v.inode(oid)
    if ino.private_id != oid: priv_mismatch += 1
    ext = extents.get(ino.private_id, [])
    tot_stored += sum(e - s for s, e in ext)
    tot_hole += covered_minus(union(iv), ext)
print('FILE_INFO set: stored(extent) bytes', tot_stored, '| covered-but-no-extent (hole/zero-fill) bytes', tot_hole, '| private_id!=oid count', priv_mismatch)

# independent cross-check via inode.is_compressed()
bad1 = sum(1 for oid in fi_by_oid if v.inode(oid).is_compressed())
bad2 = sum(1 for oid in decmpfs if not v.inode(oid).is_compressed())
print('cross-check: FILE_INFO files flagged compressed:', bad1, '| decmpfs files NOT flagged compressed:', bad2)
f.close()
