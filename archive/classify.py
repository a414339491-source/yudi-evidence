"""Classification-only dry pass for the new direct-group rule (metadata only,
no content reads): direct = FILE_INFO stream with DSTREAM-xfield binding,
minus the exclusion list; report group record counts, excluded, unbound."""
import collections, sys
from struct import unpack_from
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.util import parse_fs_object_key

EXCLUDED = {1095, 1994, 1999, 2058, 2073, 2088, 2097, 2167, 2246, 2289, 2397, 2437, 2470,
            2542, 2582, 2688, 2890, 2922, 2995, 3437, 3472, 3504, 3576, 3896, 4000, 4144,
            4292, 4439, 4585, 4730, 4876, 4915, 4948, 5020, 5059, 5164, 5237, 5311, 5350,
            5382, 5454, 5493, 5525, 5597, 5635, 5666, 5738, 5777, 5809, 5923, 6028, 6175,
            6321, 6466, 6611, 6756, 6901, 6940, 7045, 7190, 7335, 7482, 7524, 7630, 7670,
            7701, 7771, 7809, 7840, 7911, 7982, 8629, 8777, 8786, 8932, 8941}

with open(sys.argv[1], 'rb') as f:
    a = APFS(f)
    v, = a.volumes
    codec, fork, records = {}, {}, collections.defaultdict(list)
    for k, b in v.cursor().walk():
        oid, tp = parse_fs_object_key(k)
        tp = int(tp)
        if tp == 4:
            x = XAttr(None, k, b)
            if x.name == 'com.apple.decmpfs':
                h = c_apfs.decmpfs_header(x.value.xdata)
                codec[oid] = int(h.algorithm)
            elif x.name == 'com.apple.ResourceFork' and c_apfs.XATTR.DATA_STREAM in x.flags:
                fork[oid] = int(c_apfs.j_xattr_dstream(x.value.xdata).xattr_obj_id)
        elif tp == 13:
            records[oid].append(unpack_from('<H', b)[0])
    fork14 = {fork[o] for o, alg in codec.items() if alg == 14}
    def has_dstream(sid):
        try:
            ino = v.inode(sid)
        except Exception:
            return False
        return any(getattr(kk, 'name', str(kk)) == 'DSTREAM' for kk in ino.xfields.keys())
    direct = excluded = unbound = 0
    for oid, recs in records.items():
        if oid in fork14:
            continue
        if oid in EXCLUDED:
            excluded += len(recs)
        elif has_dstream(oid):
            direct += len(recs)
        else:
            unbound += len(recs)
    c14 = sum(len(records[s]) for s in fork14)
    print('direct', direct, 'codec14', c14, 'excluded', excluded, 'unbound', unbound,
          'total_in_scope', direct + c14)
