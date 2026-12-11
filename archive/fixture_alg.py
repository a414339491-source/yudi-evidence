"""Build the uncalibrated-compression-type fixture: take the first
codec-14 inode (walk order), locate its embedded decmpfs header bytes in
the raw image, and set the algorithm field 14 -> 99 in a copy."""
import shutil
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.util import parse_fs_object_key

SRC = '/root/work-appos/141-22106-021.dmg'
DST = '/root/work-appos/test-alg.dmg'

with open(SRC, 'rb') as f:
    a = APFS(f)
    v, = a.volumes
    target = None
    for k, b in v.cursor().walk():
        oid, tp = parse_fs_object_key(k)
        if int(tp) != 4:
            continue
        x = XAttr(None, k, b)
        if x.name == 'com.apple.decmpfs' and c_apfs.XATTR.DATA_STREAM not in x.flags:
            h = c_apfs.decmpfs_header(x.value.xdata)
            if int(h.algorithm) == 14:
                target = (oid, bytes(x.value.xdata), int(h.uncompressed_size))
                break
    assert target
    oid, xdata, usize = target
    print('target inode', oid, 'usize', usize, 'xdata len', len(xdata), 'hex', xdata.hex())
    # locate the algorithm field: u32 LE == 14 inside xdata
    offs = [i for i in range(len(xdata) - 3) if int.from_bytes(xdata[i:i + 4], 'little') == 14]
    print('u32==14 offsets in xdata:', offs)
    data = f.read() if False else None

with open(SRC, 'rb') as f:
    data = f.read()
pos = data.find(xdata)
assert pos >= 0, 'xdata not found verbatim'
alg_off = offs[0]
print('xdata at byte', pos, 'algorithm field at', pos + alg_off)
shutil.copyfile(SRC, DST)
with open(DST, 'r+b') as f:
    f.seek(pos + alg_off)
    f.write((99).to_bytes(4, 'little'))
print('wrote', DST)
