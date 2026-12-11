import json, struct
from collections import Counter, defaultdict
from dissect.apfs import APFS
from dissect.apfs.objects.btree_node import BTreeNode

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
BS = 4096

data = json.load(open('/root/census-b1.json'))
file_info = [tuple(x) for x in data['file_info']]
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}

# --- fext tree walk: private_id -> [(logical_addr, len_blocks, phys)] ---
fext = v.fext_tree
froot_oid = fext.root_oid if hasattr(fext, 'root_oid') else None
extents = defaultdict(list)
def fleaf(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
        if len(key) >= 16 and len(val) >= 16:
            pid, laddr = struct.unpack_from('<QQ', key, 0)
            lenflags, phys = struct.unpack_from('<QQ', val, 0)
            extents[pid].append((laddr, lenflags & 0x00FFFFFFFFFFFFFF, phys, lenflags >> 56))
seen = set()
def fwalk(node, level):
    block = int(node.address)
    if block in seen: raise ValueError('repeat fext')
    seen.add(block)
    if level == 0:
        fleaf(node); return
    for idx in range(node.nkeys):
        vrec = fext._read_value(node, idx)
        rel = struct.unpack_from('<Q', vrec)[0]
        child_block = v.omap.lookup(fext.root.object.btn_o.o_oid if False else fext._root_oid, v.xid) if False else None
        # use tree's own child resolution: index values in fext tree are physical block addrs? fall back below
        raise RuntimeError('fext walk unresolved')
try:
    fwalk(fext.root, fext.root.level)
except Exception as ex:
    print('fext manual walk failed:', ex)
    extents = None

if extents is None:
    # fallback: use dissect record iteration if available
    try:
        recs = fext.records()
        print('fext.records type:', type(recs))
    except Exception as ex2:
        print('fext.records failed:', ex2)

# diagnostics for oid 21
fi21 = sorted([x for x in file_info if x[0] == 21])
print('oid21 file_info records:', len(fi21), 'max_end:', max(x[2] + x[3]*BS for x in fi21) if fi21 else None)
print('oid21 decmpfs:', decmpfs.get(21))
ino21 = v.inode(21)
print('oid21 inode size:', ino21.size, 'is_compressed:', ino21.is_compressed, 'private_id:', ino21.private_id)
if extents:
    e21 = sorted(extents.get(21, []))
    print('oid21 extents:', len(e21), 'total_len_blocks:', sum(x[1] for x in e21), 'flags seen:', Counter(x[3] for x in e21))
    print('oid21 extent sample:', e21[:3])
json.dump({'extents': {str(k): v_ for k, v_ in (extents or {}).items()}}, open('/root/census-extents.json', 'w'))
f.close()
