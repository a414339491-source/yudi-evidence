"""Derive the exact 76 disputed stream ids + per-key attribution evidence.

Method A (census pairing reproduction): for each decmpfs inode o with
algorithm 9, candidate sid = o+1; paired if sid has FILE_INFO records and
max record end == rounded(usize(o)).
Method B (set difference): dual-style direct stream ids (all FILE_INFO
stream ids minus codec14 fork streams) minus census rest ids (all stream
ids minus every size-paired stream). The two methods must agree.
Per-key evidence: DATA_STREAM record presence, inode DSTREAM xfield,
declared dstream size, record count and coverage.
"""
import collections, json
from struct import unpack_from
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.util import parse_fs_object_key

BSIZE = 4096
path = '/root/work-sys/141-22145-021.dmg'
with open(path, 'rb') as f:
    a = APFS(f)
    v, = a.volumes
    codec = {}
    fork = {}
    records = collections.defaultdict(list)
    dstream_rec = {}   # inode oid -> declared size (from DATA_STREAM record)
    for k, b in v.cursor().walk():
        oid, tp = parse_fs_object_key(k)
        tp = int(tp)
        if tp == 4:
            x = XAttr(None, k, b)
            if x.name == 'com.apple.decmpfs':
                h = c_apfs.decmpfs_header(x.value.xdata)
                codec[oid] = (int(h.algorithm), int(h.uncompressed_size))
            elif x.name == 'com.apple.ResourceFork' and c_apfs.XATTR.DATA_STREAM in x.flags:
                ds = c_apfs.j_xattr_dstream(x.value.xdata)
                fork[oid] = int(ds.xattr_obj_id)
        elif tp == 13:
            off = int.from_bytes(k[8:15], 'little')
            blocks = unpack_from('<H', b)[0]
            records[oid].append((off, blocks))
    fork_streams = set(fork.values())
    def rounded(n): return ((n + BSIZE - 1) // BSIZE) * BSIZE
    paired = {}
    for o, (alg, usize) in codec.items():
        sid = o + 1
        if sid in records and max(off + blk * BSIZE for off, blk in records[sid]) == rounded(usize):
            paired[sid] = o
    paired9 = sorted(sid for sid, o in paired.items() if codec[o][0] == 9)
    rest = set(records) - set(paired)
    dual_direct = set(records) - fork_streams
    diff = sorted(dual_direct - rest)
    print('paired9 count', len(paired9), 'diff count', len(diff), 'identical:', paired9 == diff)
    rows = []
    for sid in diff:
        ino = v.inode(sid)
        declared = None
        for xf_key, xf_val in ino.xfields.items():
            if getattr(xf_key, 'name', str(xf_key)) == 'DSTREAM':
                if isinstance(xf_val, tuple):
                    declared = int(xf_val[0])
                elif hasattr(xf_val, 'size'):
                    declared = int(xf_val.size)
                else:
                    raw = bytes(xf_val)
                    declared = int.from_bytes(raw[:8], 'little')
        recs = records[sid]
        cov = sum(b * BSIZE for _, b in recs)
        rows.append({
            'stream_id': sid,
            'owner_inode': sid,
            'paired_codec9_inode': paired[sid],
            'inode_has_dstream_xfield': declared is not None,
            'dstream_declared_size': declared,
            'records': len(recs),
            'coverage_bytes': cov,
            'coverage_equals_rounded_size': declared is not None and cov == rounded(declared),
        })
    tot_r = sum(r['records'] for r in rows)
    tot_c = sum(r['coverage_bytes'] for r in rows)
    print('total records', tot_r, 'total coverage', tot_c)
    print('all have dstream xfield:', all(r['inode_has_dstream_xfield'] for r in rows))
    print('all coverage==rounded(size):', all(r['coverage_equals_rounded_size'] for r in rows))
    json.dump(rows, open('/root/work-appos/keys76.json', 'w'), indent=1)
    print('wrote /root/work-appos/keys76.json')
