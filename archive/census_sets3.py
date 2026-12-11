import json, struct
from collections import defaultdict
from dissect.apfs import APFS
from dissect.apfs.objects.btree_node import BTreeNode
f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f); v = disk.volumes[0]; tree = v.root_tree; root_oid = v.object.apfs_root_tree_oid
sizes = {}
def parse(oid, val):
    size = None
    if len(val) >= 92:
        off = 92
        while off + 4 <= len(val):
            xtype, xflags, xlen = struct.unpack_from('<BBH', val, off)
            if xtype == 8 and xlen >= 8: size = struct.unpack_from('<Q', val, off + 4)[0]; break
            if xlen == 0 and xtype == 0: break
            off += 4 + ((xlen + 3) & ~3)
    sizes[oid] = size
def leaf(node):
    buf = bytes(node.block); base = node._key_offset; vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        if len(key) < 8: continue
        hdr = struct.unpack_from('<Q', key, 0)[0]
        if hdr >> 60 != 3: continue
        parse(hdr & 0x0FFFFFFFFFFFFFFF, buf[vend - e.v.off: vend - e.v.off + e.v.len])
seen = set()
def walk(node, level):
    block = int(node.address)
    if block in seen: raise ValueError('repeat')
    seen.add(block)
    if level == 0: leaf(node); return
    for idx in range(node.nkeys):
        rel = struct.unpack_from('<Q', tree._read_value(node, idx))[0]
        walk(BTreeNode.from_address(disk, v.omap.lookup(root_oid + rel, v.xid)), level - 1)
walk(tree.root, tree.root.level)
nonnull = {o: s for o, s in sizes.items() if s is not None}
print(json.dumps({'inodes': len(sizes), 'with_dstream_size': len(nonnull),
                  'zero_size': sum(1 for s in nonnull.values() if s == 0),
                  'sample': dict(list(nonnull.items())[:5])}, indent=1))
f.close()
