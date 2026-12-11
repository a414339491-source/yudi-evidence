import json, struct
from collections import Counter, defaultdict
from dissect.apfs import APFS
from dissect.apfs.objects.btree_node import BTreeNode

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
tree = v.root_tree
root_oid = v.object.apfs_root_tree_oid

# walk leaves, parse TOC keys/values raw
def leaf_records(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
        yield key, val

seen = set()
type_counts = Counter()
file_info = []   # (oid, info_type, lba, hashed_len, hash_size)
decmpfs = {}     # oid -> (algorithm, uncompressed_size, xattr_val_len)
inode_flags = {} # oid -> bsd_flags
def walk(node, level):
    block = int(node.address)
    if block in seen: raise ValueError('repeat')
    seen.add(block)
    if level == 0:
        for key, val in leaf_records(node):
            if len(key) < 8: continue
            hdr = struct.unpack_from('<Q', key, 0)[0]
            oid = hdr & 0x0FFFFFFFFFFFFFFF
            rtype = hdr >> 60
            type_counts[rtype] += 1
            if rtype == 13 and len(key) >= 16:
                info_and_lba = struct.unpack_from('<Q', key, 8)[0]
                itype = info_and_lba >> 56
                lba = info_and_lba & 0x00FFFFFFFFFFFFFF
                hashed_len, hash_size = struct.unpack_from('<HB', val, 0)
                file_info.append((oid, itype, lba, hashed_len, hash_size))
            elif rtype == 4:
                # xattr key: hdr + u16 name_len + name
                if len(key) >= 10:
                    nlen = struct.unpack_from('<H', key, 8)[0]
                    name = key[10:10+nlen].rstrip(b'\x00').decode('utf-8', 'replace')
                    if name == 'com.apple.decmpfs':
                        # xattr val: u16 flags, u16 len, data
                        xflags, xlen = struct.unpack_from('<HH', val, 0)
                        data = val[4:4+xlen]
                        if len(data) >= 16:
                            magic, algo, usize = struct.unpack_from('<IIQ', data, 0)
                            decmpfs[oid] = (algo, usize, xlen, magic)
            elif rtype == 3:
                # inode val: j_inode_val — bsd_info at offset 88? capture raw for later; flags via dissect later
                pass
        return
    for idx in range(node.nkeys):
        vrec = tree._read_value(node, idx)
        rel = struct.unpack_from('<Q', vrec)[0]
        child_block = v.omap.lookup(root_oid + rel, v.xid)
        walk(BTreeNode.from_address(disk, child_block), level - 1)

walk(tree.root, tree.root.level)
print('record type counts:', dict(type_counts))
print('FILE_INFO records:', len(file_info))
print('FILE_INFO info types:', Counter(x[1] for x in file_info))
print('hashed_len distribution (top):', Counter(x[3] for x in file_info).most_common(8))
print('hash_size values:', Counter(x[4] for x in file_info))
print('distinct oids with FILE_INFO:', len(set(x[0] for x in file_info)))
print('decmpfs xattr files:', len(decmpfs))
print('decmpfs algorithms:', Counter(x[0] for x in decmpfs.values()))
print('sample file_info:', file_info[:3])
print('sample decmpfs:', list(decmpfs.items())[:3])
json.dump({'file_info': file_info, 'decmpfs': {str(k): v_ for k, v_ in decmpfs.items()}}, open('/root/census-b1.json', 'w'))
f.close()
