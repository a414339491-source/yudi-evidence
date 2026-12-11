"""Build two controlled-failure fixture copies of the AppOS DMG.

decode copy: zero the payload (after the 4-byte prefix) of chunk 0 of the
first codec14 ResourceFork stream -> decoder must fail or short-output.
unsup copy: flip the hash_size byte (32 -> 31) of one FILE_INFO record
value inside the fsroot leaf -> dispatch must stop as unsupported.
Original image untouched; fixtures are separate files.
"""
import collections, shutil, sys
from struct import unpack_from
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.cursor import Cursor
from dissect.apfs.util import parse_fs_object_key

SRC = '/root/work-appos/141-22106-021.dmg'
DEC = '/root/work-appos/test-decode.dmg'
UNS = '/root/work-appos/test-unsup.dmg'
BSIZE = 4096

with open(SRC, 'rb') as f:
    a = APFS(f)
    v, = a.volumes
    codec = {}
    fork = {}
    records = collections.defaultdict(list)
    first_hash = None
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
                fork[oid] = (int(ds.xattr_obj_id), int(ds.dstream.size))
        elif tp == 13:
            records[oid].append(b[3:])
            if first_hash is None:
                first_hash = (oid, b[3:])
    ext = collections.defaultdict(list)
    for k, b in Cursor(v.fext_tree).walk():
        x = c_apfs.fext_tree_key(k)
        y = c_apfs.fext_tree_val(b)
        ext[int(x.private_id)].append((int(x.logical_addr), int(y.phys_block_num),
                                       int(y.len_and_flags & c_apfs.J_FILE_EXTENT_LEN_MASK)))
    fork14 = {fork[o][0]: fork[o][1] for o, (alg, u) in codec.items() if alg == 14 and o in fork}
    sid = sorted(fork14)[0]
    fsz = fork14[sid]
    # read fork raw via extents
    raw = bytearray(fsz)
    for logical, physical, span in sorted(ext[sid]):
        f.seek(physical * BSIZE)
        raw[logical:logical + span] = f.read(span)
    usize = [u for o, (alg, u) in codec.items() if fork.get(o, (None,))[0] == sid][0]
    count = (usize + 65535) // 65536
    offsets = unpack_from('<' + 'I' * (count + 1), raw)
    ch_start, ch_end = offsets[0], offsets[1]
    print('decode fixture: stream', sid, 'fork_size', fsz, 'chunk0', ch_start, ch_end,
          'stream_records', len(records[sid]))
    # physical position of chunk0 payload
    def phys_pos(stream_off):
        for logical, physical, span in sorted(ext[sid]):
            if logical <= stream_off < logical + span:
                return physical * BSIZE + (stream_off - logical)
        raise SystemExit('chunk outside extents')
    p0 = phys_pos(ch_start)
    print('chunk0 physical byte offset', p0, 'prefix', bytes(raw[ch_start:ch_start + 4]))

shutil.copyfile(SRC, DEC)
with open(DEC, 'r+b') as f:
    f.seek(p0 + 4)
    f.write(b'\x00' * (ch_end - ch_start - 4))
print('wrote decode fixture', DEC)

# unsup fixture: locate first FILE_INFO value bytes in the raw image
oid0, hash0 = first_hash
with open(SRC, 'rb') as f:
    data = f.read()
pos = data.find(hash0)
assert pos > 3
val_start = pos - 3
assert data[val_start + 2] == 32, data[val_start:val_start + 4].hex()
print('unsup fixture: record oid', oid0, 'value at byte', val_start,
      'block', val_start // BSIZE)
shutil.copyfile(SRC, UNS)
with open(UNS, 'r+b') as f:
    f.seek(val_start + 2)
    f.write(bytes([31]))
print('wrote unsup fixture', UNS)
