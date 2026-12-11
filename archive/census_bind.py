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

# collect xattrs for the two names: oid -> {name: (flags, xdata)}
xa = defaultdict(dict)
def leaf(node):
    buf = bytes(node.block)
    base = node._key_offset
    vend = len(buf) - (40 if node.is_root else 0)
    for e in node.toc:
        key = buf[base + e.k.off: base + e.k.off + e.k.len]
        if len(key) < 8: continue
        hdr = struct.unpack_from('<Q', key, 0)[0]
        if hdr >> 60 != 4: continue
        oid = hdr & 0x0FFFFFFFFFFFFFFF
        nlen = struct.unpack_from('<H', key, 8)[0]
        name = key[10:10+nlen].rstrip(b'\x00')
        if name in (b'com.apple.ResourceFork', b'com.apple.decmpfs'):
            val = buf[vend - e.v.off: vend - e.v.off + e.v.len]
            xflags, xlen = struct.unpack_from('<HH', val, 0)
            xa[oid][name.decode()] = (xflags, val[4:4+xlen])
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
fi_by_id = defaultdict(list)
for oid, itype, lba, hlen, hsize in data['file_info']:
    fi_by_id[oid].append((lba, lba + hlen * BS))
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}

def stated_id(xentry):
    xflags, xdata = xentry
    # XATTR flag DATA_STREAM = 0x0001 (c_apfs flag XATTR); streamed xdata is
    # j_xattr_dstream { uint64 xattr_obj_id; j_dstream dstream; }
    if (xflags & 0x0001) and len(xdata) >= 48:
        return struct.unpack_from('<Q', xdata, 0)[0]
    return None

def stats(ids):
    recs = 0; sigma = 0
    for i in ids:
        iv = fi_by_id.get(i, [])
        recs += len(iv); sigma += sum(e - s for s, e in iv)
    return recs, sigma

result = {}
for algo in (14, 9):
    oids = [o for o, x in decmpfs.items() if x[0] == algo]
    bound_rf, bound_ds, bound_ino, unbound = [], [], [], []
    agree = 0
    for o in oids:
        sid = None; via = None
        if 'com.apple.ResourceFork' in xa.get(o, {}):
            sid = stated_id(xa[o]['com.apple.ResourceFork']); via = 'rf'
        if sid is None and 'com.apple.decmpfs' in xa.get(o, {}):
            sid = stated_id(xa[o]['com.apple.decmpfs']); via = 'ds'
        if sid is not None:
            if sid == o + 1: agree += 1
            if sid in fi_by_id:
                (bound_rf if via == 'rf' else bound_ds).append(sid)
            else:
                unbound.append(o)
            continue
        # inline: inode DSTREAM xfield -> stream keyed by oid
        try:
            ino = v.inode(o)
            has_ds = c_apfs.INO_EXT_TYPE.DSTREAM in ino.xfields
        except Exception:
            has_ds = False
        if has_ds and o in fi_by_id:
            bound_ino.append(o)
        else:
            unbound.append(o)
    r1, s1 = stats(bound_rf); r2, s2 = stats(bound_ds); r3, s3 = stats(bound_ino)
    result[algo] = {'files': len(oids), 'bound_rf': len(bound_rf), 'bound_decmpfs_stream': len(bound_ds),
                    'bound_inode_dstream': len(bound_ino), 'unbound': len(unbound), 'stated_id_eq_oid_plus_1': agree,
                    'bound_records': r1 + r2 + r3, 'bound_sigma': s1 + s2 + s3}
print(json.dumps(result, indent=1))
f.close()
