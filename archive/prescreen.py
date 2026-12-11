"""SystemOS metadata pre-classification (read-only, no content decode).

Walks fsroot once: decmpfs heads + ResourceFork stream bindings +
FILE_INFO record census. Attributes every fork stream's records and
logical coverage bytes to its inode's declared compression algorithm.
Reports anomalies explicitly. Does not read or decode file content.
"""
import collections, hashlib, json, sys
from struct import unpack_from
from uuid import UUID
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.util import parse_fs_object_key

BSIZE = 4096
EXPECT_UUID = '[REDACTED]'
EXPECT_XID = 23

def main(path):
    with open(path, 'rb') as f:
        a = APFS(f)
        v, = a.volumes
        assert a.block_size == BSIZE
        assert bytes(v.object.apfs_vol_uuid) == UUID(EXPECT_UUID).bytes, 'volume UUID mismatch'
        xid = getattr(v, 'xid', None)
        if xid is None:
            xid = getattr(getattr(v, 'superblock', None), 'apfs_checkpoint_xid', None)
        codec = {}          # inode -> (algorithm, uncompressed_size)
        fork = {}           # inode -> (stream_id, fork_size)
        fork_owner = {}     # stream_id -> inode
        dup_streams = []    # stream ids claimed by >1 inode
        records = collections.defaultdict(list)  # stream_id -> [(off, blocks)]
        dstream_inodes = set()  # inode oids carrying a DATA_STREAM record
        for k, b in v.cursor().walk():
            oid, tp = parse_fs_object_key(k)
            tp = int(tp)
            if tp == 4:
                x = XAttr(None, k, b)
                if x.name == 'com.apple.decmpfs':
                    h = c_apfs.decmpfs_header(x.value.xdata)
                    codec[oid] = (int(h.algorithm), int(h.uncompressed_size),
                                  bool(c_apfs.XATTR.DATA_STREAM in x.flags))
                elif x.name == 'com.apple.ResourceFork' and c_apfs.XATTR.DATA_STREAM in x.flags:
                    ds = c_apfs.j_xattr_dstream(x.value.xdata)
                    sid = int(ds.xattr_obj_id)
                    fork[oid] = (sid, int(ds.dstream.size))
                    if sid in fork_owner and fork_owner[sid] != oid:
                        dup_streams.append((sid, fork_owner[sid], oid))
                    fork_owner[sid] = oid
            elif tp == 6:
                dstream_inodes.add(oid)
            elif tp == 13:
                off = int.from_bytes(k[8:15], 'little')
                blocks = unpack_from('<H', b)[0]
                records[oid].append((off, blocks))
    by_alg = collections.defaultdict(lambda: {'files': 0, 'records': 0, 'coverage': 0})
    missing_head = []       # fork inode without decmpfs head
    external_head = []      # decmpfs head stored as external stream (DATA_STREAM flag)
    fork_no_records = []    # fork streams with zero FILE_INFO records
    for inode, (sid, fsz) in sorted(fork.items()):
        n = len(records.get(sid, []))
        cov = sum(blocks * BSIZE for _, blocks in records.get(sid, []))
        if inode not in codec:
            missing_head.append((inode, sid, n, cov))
            continue
        alg, usize, ext_flag = codec[inode]
        if ext_flag:
            external_head.append((inode, sid))
        by_alg[alg]['files'] += 1
        by_alg[alg]['records'] += n
        by_alg[alg]['coverage'] += cov
        if n == 0:
            fork_no_records.append((inode, sid))
    codec_no_fork = [(ino, codec[ino][0]) for ino in sorted(codec) if ino not in fork]
    fork_stream_ids = set(fork_owner)
    unattributed = [(sid, len(records[sid])) for sid in sorted(records)
                    if sid not in fork_stream_ids and sid not in dstream_inodes]
    out = {
        'volume_uuid': EXPECT_UUID, 'xid': xid,
        'fork_streams_total': len(fork),
        'by_algorithm': {str(k): v for k, v in sorted(by_alg.items())},
        'missing_head': missing_head,
        'external_head': external_head,
        'duplicate_stream_claims': dup_streams,
        'codec_without_fork_count': len(codec_no_fork),
        'codec_without_fork_by_alg': dict(collections.Counter(a for _, a in codec_no_fork)),
        'fork_streams_zero_records': fork_no_records,
        'note': 'unattributed = FILE_INFO streams that are neither fork streams nor DATA_STREAM inode streams',
        'unattributed_stream_count': len(unattributed),
        'unattributed_records': sum(n for _, n in unattributed),
    }
    print(json.dumps(out, indent=2))

if __name__ == '__main__':
    main(sys.argv[1])
