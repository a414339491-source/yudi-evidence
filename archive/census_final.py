import json, struct
from collections import defaultdict, Counter
from dissect.apfs import APFS

f = open('/root/work-sys/141-22145-021.dmg', 'rb')
disk = APFS(f)
v = disk.volumes[0]
BS = 4096
data = json.load(open('/root/census-b1.json'))
fi_by_id = defaultdict(list)
for oid, itype, lba, hlen, hsize in data['file_info']:
    fi_by_id[oid].append((lba, lba + hlen * BS))
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}

def rounded(n): return ((n + BS - 1) // BS) * BS
def stats(ids):
    recs = 0; sigma = 0; union = 0
    for i in ids:
        iv = fi_by_id.get(i, [])
        recs += len(iv); sigma += sum(e - s for s, e in iv)
        u = 0; cs = ce = None
        for s, e in sorted(iv):
            if cs is None: cs, ce = s, e
            elif s > ce: u += ce - cs; cs, ce = s, e
            else: ce = max(ce, e)
        if cs is not None: u += ce - cs
        union += u
    return recs, sigma, union, sigma - union

paired = {}   # stream_id -> inode oid
unexplained = []
for o, (algo, usize, _, _) in decmpfs.items():
    sid = o + 1
    if sid in fi_by_id and max(e for _, e in fi_by_id[sid]) == rounded(usize):
        paired[sid] = o
    else:
        unexplained.append(o)
print('paired compressed streams:', len(paired), '| unexplained compressed files:', len(unexplained), Counter(decmpfs[o][0] for o in unexplained))
print('unexplained with fi at oid+1 but size mismatch:', sum(1 for o in unexplained if (o + 1) in fi_by_id))

out = {}
for algo in (14, 9):
    sids = [sid for sid, o in paired.items() if decmpfs[o][0] == algo]
    r, s, u, ov = stats(sids)
    out[f'algo{algo}'] = {'files': len(sids), 'records': r, 'sigma': s, 'union': u, 'overlap': ov}
rest = [i for i in fi_by_id if i not in paired]
r, s, u, ov = stats(rest)
out['uncompressed_side'] = {'stream_ids': len(rest), 'records': r, 'sigma': s, 'union': u, 'overlap': ov}
print(json.dumps(out, indent=1))

# fext totals in bytes + hole bytes for uncompressed side
fext = v.fext_tree
ext = defaultdict(list)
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
            ext[pid].append((laddr, laddr + (lenflags & 0x00FFFFFFFFFFFFFF)))
        return
    for idx in range(node.nkeys):
        fwalk(fext._node_child(node, idx), level - 1)
fwalk(fext.root, fext.root.level)
print('fext total stored bytes over all fi ids:', sum(sum(e - s for s, e in ext[i]) for i in fi_by_id))

def hole_bytes(fid):
    iv = []
    for s, e in sorted(fi_by_id[fid]):
        if iv and s <= iv[-1][1]: iv[-1][1] = max(iv[-1][1], e)
        else: iv.append([s, e])
    ev = []
    for s, e in sorted(ext.get(fid, [])):
        if ev and s <= ev[-1][1]: ev[-1][1] = max(ev[-1][1], e)
        else: ev.append([s, e])
    total = 0; j = 0
    for s, e in iv:
        cur = s
        while j < len(ev) and ev[j][1] <= cur: j += 1
        k = j
        while k < len(ev) and ev[k][0] < e:
            if ev[k][0] > cur: total += min(ev[k][0], e) - cur
            cur = max(cur, ev[k][1])
            if cur >= e: break
            k += 1
        if cur < e: total += e - cur
    return total
print('uncompressed-side hole (covered, no extent) bytes:', sum(hole_bytes(i) for i in rest))
print('uncompressed-side stored bytes:', sum(sum(e - s for s, e in ext[i]) for i in rest))
print('compressed-paired stored (extent) bytes:', sum(sum(e - s for s, e in ext[i]) for i in paired))
f.close()
