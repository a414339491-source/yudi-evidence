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

priv = {}          # inode oid -> private_id
rf_stream = {}     # inode oid -> resourcefork stream private_id (from xattr val dstream)
def leaf(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        if len(key) < 8: continue
        hdr = struct.unpack_from('<Q', key, 0)[0]
        oid = hdr & 0x0FFFFFFFFFFFFFFF
        rtype = hdr >> 60
        val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
        if rtype == 3 and len(val) >= 16:
            priv[oid] = struct.unpack_from('<Q', val, 8)[0]
        elif rtype == 4 and len(key) >= 10:
            nlen = struct.unpack_from('<H', key, 8)[0]
            name = key[10:10+nlen].rstrip(b'\x00')
            if name == b'com.apple.ResourceFork' and len(val) >= 4:
                xflags, xlen = struct.unpack_from('<HH', val, 0)
                data = val[4:4+xlen]
                # non-embedded xattr: data is j_data_stream {u64 size, u64 alloced, u64 crypto, ...} preceded by stream id?
                rf_stream[oid] = (xflags, len(data), data[:32].hex())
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
file_info = [tuple(x) for x in data['file_info']]
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}
fi_ids = set(x[0] for x in file_info)
priv_values = set(priv.values())
print('fi ids:', len(fi_ids), '| fi ids present as some inode private_id:', len(fi_ids & priv_values), '| fi ids equal to an inode oid:', len(fi_ids & set(priv)))
print('sample rf xattr (oid 21):', rf_stream.get(21))
print('rf xattrs total:', len(rf_stream), '| among compressed:', sum(1 for o in decmpfs if o in rf_stream))

# fext extents keyed by private_id
fext = v.fext_tree
extents = defaultdict(int)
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
            extents[pid] += (lenflags & 0x00FFFFFFFFFFFFFF) * BS
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)
print('fext private_ids:', len(extents), '| fi ids with extents:', len(fi_ids & set(extents)), '| total extent bytes over fi ids:', sum(extents[i] for i in fi_ids & set(extents)))
f.close()
