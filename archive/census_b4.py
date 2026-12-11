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
fi_by_oid = defaultdict(list)
for oid, itype, lba, hlen, hsize in file_info:
    fi_by_oid[oid].append((lba, hlen * BS))

# --- fext walk via _node_child ---
fext = v.fext_tree
extents = defaultdict(list)
seen = set()
def fwalk(node, level):
    block = int(node.address)
    if block in seen: raise ValueError('repeat fext')
    seen.add(block)
    if level == 0:
        for idx in range(node.nkeys):
            key = fext._read_key(node, idx)
            val = fext._read_value(node, idx)
            pid, laddr = struct.unpack_from('<QQ', key, 0)
            lenflags, phys = struct.unpack_from('<QQ', val, 0)
            extents[pid].append((laddr, (lenflags & 0x00FFFFFFFFFFFFFF) * BS, phys, lenflags >> 56))
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)
print('fext nodes:', len(seen), 'private_ids with extents:', len(extents))
print('fext flags seen:', Counter(x[3] for lst in extents.values() for x in lst))

def union_len(intervals):
    if not intervals: return 0
    iv = sorted(intervals)
    total = 0; cs, ce = iv[0]
    for s, e in iv[1:]:
        if s > ce: total += ce - cs; cs, ce = s, e
        else: ce = max(ce, e)
    return total + ce - cs

inter = sorted(set(fi_by_oid) & set(decmpfs))
print('compressed files total:', len(decmpfs), '| with FILE_INFO:', len(inter), '| FILE_INFO files total:', len(fi_by_oid))
# diagnostics: 3 intersection files
for oid in inter[:3]:
    iv = [(l, l + n) for l, n in fi_by_oid[oid]]
    ino = v.inode(oid)
    ext = sorted(extents.get(ino.private_id, []))
    print(f'oid {oid} algo {decmpfs[oid][0]} uncomp {decmpfs[oid][1]} inode.size {ino.size} priv {ino.private_id} '
          f'fi_records {len(iv)} union_end {max(e for _, e in iv)} stored_bytes {sum(x[1] for x in ext)} extents {len(ext)}')

def agg(oids):
    recs = 0; sigma = 0; union = 0
    for oid in oids:
        iv = [(l, l + n) for l, n in fi_by_oid.get(oid, [])]
        recs += len(iv); sigma += sum(e - s for s, e in iv); union += union_len(iv)
    return recs, sigma, union, sigma - union

groups = {}
for algo in (14, 9):
    oids = [o for o in inter if decmpfs[o][0] == algo]
    recs, sigma, union, overlap = agg(oids)
    stored = 0; files_with_ext = 0
    for oid in oids:
        ino = v.inode(oid)
        ext = extents.get(ino.private_id, [])
        if ext: files_with_ext += 1
        stored += sum(x[1] for x in ext)
    groups[algo] = {'files_with_fileinfo': len(oids), 'records': recs, 'sigma_bytes': sigma,
                    'union_bytes': union, 'overlap_bytes': overlap, 'stored_bytes_via_extents': stored,
                    'files_with_extents': files_with_ext}
print(json.dumps(groups, indent=2))
allrecs, allsigma, allunion, alloverlap = agg(list(fi_by_oid))
print('ALL FILE_INFO: files', len(fi_by_oid), 'records', allrecs, 'sigma', allsigma, 'union', allunion, 'overlap', alloverlap)
comp_all = [o for o in decmpfs]
print('compressed files without FILE_INFO:', len(comp_all) - len(inter))
json.dump({'groups': groups, 'inter_count': len(inter)}, open('/root/census-b4.json', 'w'))
f.close()
