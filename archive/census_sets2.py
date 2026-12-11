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

data = json.load(open('/root/census-b1.json'))
fi_by_id = defaultdict(list)
for oid, itype, lba, hlen, hsize in data['file_info']:
    fi_by_id[oid].append((lba, hlen))
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}

# fsroot walk: parse inode values -> DSTREAM xfield (type 8) size per inode
DSTREAM_TYPE = 8
inode_dstream = {}   # oid -> dstream size or None (no xfield)
def parse_inode_val(oid, val):
    # j_inode_val fixed part = 92 bytes, then xfields {u8 type, u8 flags, u16 len}
    size = None
    if len(val) >= 92:
        off = 92
        while off + 4 <= len(val):
            xtype, xflags, xlen = struct.unpack_from('<BBH', val, off)
            if xtype == DSTREAM_TYPE and xlen >= 8:
                size = struct.unpack_from('<Q', val, off + 4)[0]
                break
            if xlen == 0 and xtype == 0: break
            off += 4 + ((xlen + 3) & ~3)
    inode_dstream[oid] = size

def leaf(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        if len(key) < 8: continue
        hdr = struct.unpack_from('<Q', key, 0)[0]
        if hdr >> 60 != 3: continue
        oid = hdr & 0x0FFFFFFFFFFFFFFF
        val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
        parse_inode_val(oid, val)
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

A9 = {o for o, x in decmpfs.items() if x[0] == 9}
# B recompute (same rule as census_sets): no records on oid / oid+1 / stated streams.
# stated streams only exist for ResourceFork holders; codec-9 files have none (proven 0 in sets run for B;
# here approximate stated check via fi presence on oid+1 which is the fork position).
B = set()
for o in decmpfs:
    if o not in fi_by_id and (o + 1) not in fi_by_id:
        B.add(o)
B9 = B & A9
b_with_dstream = {o: inode_dstream.get(o) for o in sorted(B9) if inode_dstream.get(o) is not None}
b_parse_missing = [o for o in sorted(B9) if o not in inode_dstream]

# item 3 precise: the 76 = A9 \ B ; their oid+1 streams
A9mB = sorted(A9 - B)
rows = []
for o in A9mB:
    s = o + 1
    recs = fi_by_id.get(s, [])
    rows.append({
        'codec9_inode': o, 'stream': s,
        'stream_is_inode': s in inode_dstream,
        'stream_is_decmpfs': s in decmpfs,
        'records_on_stream': len(recs),
        'coverage_bytes': sum(h * BS for _, h in recs),
        'neighbor_dstream_size': inode_dstream.get(s),
    })
streams_distinct = len({r['stream'] for r in rows})
all_streams_are_plain_inodes = all(r['stream_is_inode'] and not r['stream_is_decmpfs'] for r in rows)
# global accounting
total_records = sum(len(x) for x in fi_by_id.values())
print(json.dumps({
    'inodes_parsed': len(inode_dstream),
    'B9_size': len(B9),
    'B9_with_dstream_xfield': len(b_with_dstream),
    'B9_dstream_sizes_sample': dict(list(b_with_dstream.items())[:5]),
    'B9_parse_missing': len(b_parse_missing),
    'A9_minus_B': len(A9mB),
    'distinct_neighbor_streams': streams_distinct,
    'records_on_those_streams': sum(r['records_on_stream'] for r in rows),
    'coverage_on_those_streams': sum(r['coverage_bytes'] for r in rows),
    'all_76_streams_are_plain_inode_main_streams': all_streams_are_plain_inodes,
    'total_file_info_records': total_records,
    'rows_sample': rows[:6],
}, indent=1))
f.close()
