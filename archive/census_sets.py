import json, struct
from collections import defaultdict, Counter
from dissect.apfs import APFS
from dissect.apfs import c_apfs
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

# one fsroot walk: inode oids, xattr stated ids, sibling ids
inode_oids = set()
xa = defaultdict(dict)          # oid -> {name: (flags, xdata)}
sibling_ids = set()             # ids appearing in SIBLING_LINK records (key sibling id + value parent/sibling)
def leaf(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        if len(key) < 8: continue
        hdr = struct.unpack_from('<Q', key, 0)[0]
        rtype = hdr >> 60
        oid = hdr & 0x0FFFFFFFFFFFFFFF
        val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
        if rtype == 3:
            inode_oids.add(oid)
        elif rtype == 4:
            nlen = struct.unpack_from('<H', key, 8)[0]
            name = key[10:10+nlen].rstrip(b'\x00')
            if name in (b'com.apple.ResourceFork', b'com.apple.decmpfs'):
                xflags, xlen = struct.unpack_from('<HH', val, 0)
                xa[oid][name.decode()] = (xflags, val[4:4+xlen])
        elif rtype == 12:
            # sibling link: key = hdr + u64 sibling_id ; value = j_sibling_val {u64 parent_id, u16 len, name}
            if len(key) >= 16:
                sibling_ids.add(struct.unpack_from('<Q', key, 8)[0])
            sibling_ids.add(oid)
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

def stated_id(xentry):
    xflags, xdata = xentry
    if (xflags & 0x0001) and len(xdata) >= 48:
        return struct.unpack_from('<Q', xdata, 0)[0]
    return None

# fext stream ids (manual walk, key = <private_id, logical_addr>)
fext_ids = defaultdict(int)
fext = v.fext_tree
fseen = set()
def fwalk(node, level):
    block = int(node.address)
    if block in fseen: raise ValueError('repeat fext')
    fseen.add(block)
    if level == 0:
        for idx in range(node.nkeys):
            key = fext._read_key(node, idx)
            pid, laddr = struct.unpack_from('<QQ', key, 0)
            fext_ids[int(pid)] += 1
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)

# ---------- item 2: sets ----------
A9 = {o for o, x in decmpfs.items() if x[0] == 9}
A14 = {o for o, x in decmpfs.items() if x[0] == 14}
def has_records(o):
    cands = {o, o + 1}
    for nm, xe in xa.get(o, {}).items():
        sid = stated_id(xe)
        if sid is not None: cands.add(sid)
    return any(c in fi_by_id for c in cands), cands
B = set()
for o in decmpfs:
    hr, _ = has_records(o)
    if not hr: B.add(o)
item2 = {
    'A9_codec9_files': len(A9),
    'A14_codec14_files': len(A14),
    'B_no_records_on_any_candidate_stream': len(B),
    'A9_and_B': len(A9 & B),
    'A9_minus_B': len(A9 - B),
    'B_minus_A9': len(B - A9),
    'B_and_A14': len(B & A14),
    'A9_minus_B_sample': sorted(A9 - B)[:8],
    'B_sample': sorted(B)[:8],
}
# for B members: structural stream existence (ResourceFork present? DSTREAM xfield?)
b_rf = 0; b_dsfield = 0; b_checked = 0
for o in sorted(B):
    if 'com.apple.ResourceFork' in xa.get(o, {}): b_rf += 1
    try:
        ino = v.inode(o)
        if c_apfs.INO_EXT_TYPE.DSTREAM in ino.xfields: b_dsfield += 1
        b_checked += 1
    except Exception:
        pass
item2['B_with_resourcefork_xattr'] = b_rf
item2['B_with_inode_dstream_xfield'] = b_dsfield
item2['B_inodes_checked'] = b_checked

# ---------- item 3: the unbound records ----------
bound_streams = set()
for oid in fi_by_id:
    if oid in inode_oids and oid not in decmpfs:
        bound_streams.add(oid)                      # plain main streams
for o in A14:
    xe = xa.get(o, {}).get('com.apple.ResourceFork')
    if xe:
        sid = stated_id(xe)
        if sid is not None and sid in fi_by_id: bound_streams.add(sid)
unbound = {sid: recs for sid, recs in fi_by_id.items() if sid not in bound_streams}
n_unbound_records = sum(len(r) for r in unbound.values())
# reverse index: stated-by
stated_by = {}
for o, names in xa.items():
    for nm, xe in names.items():
        sid = stated_id(xe)
        if sid is not None: stated_by.setdefault(sid, []).append((o, nm))
oid_plus1_owner = {}
for o in decmpfs: oid_plus1_owner[o + 1] = o
details = []
for sid, recs in sorted(unbound.items()):
    d = {'stream_id': sid, 'records': len(recs),
         'coverage_bytes': sum(h * BS for _, h in recs),
         'inode_with_this_oid_exists': sid in inode_oids,
         'is_oid_plus_1_of': oid_plus1_owner.get(sid),
         'owner_algo_if_plus1': (decmpfs[oid_plus1_owner[sid]][0] if sid in oid_plus1_owner else None),
         'stated_by_xattrs': stated_by.get(sid, []),
         'fext_extents': fext_ids.get(sid, 0),
         'is_sibling_id': sid in sibling_ids}
    details.append(d)
item3 = {'unbound_stream_count': len(unbound), 'unbound_records': n_unbound_records, 'details': details}

print(json.dumps({'item2': item2, 'item3': item3}, indent=1))
f.close()
