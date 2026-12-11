"""Derive and lock the in-scope key set (stream id + logical offset) for a
volume, using the same selection rules and canonical ordering as the
verifier. Writes the key list file and prints counts + SHA-256."""
import collections, hashlib, sys
from struct import unpack_from
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.util import parse_fs_object_key

dmg = sys.argv[1]
excluded = {int(x) for x in sys.argv[2].split(',') if x.strip()} if len(sys.argv) > 2 else set()
out_path = sys.argv[3] if len(sys.argv) > 3 else None

with open(dmg, 'rb') as f:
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
            off = int.from_bytes(k[8:15], 'little')
            blocks = unpack_from('<H', b)[0]
            records[oid].append((off, blocks, b[3:]))
    fork14 = {fork[o] for o, alg in codec.items() if alg == 14}
    def has_dstream(sid):
        try:
            ino = v.inode(sid)
        except Exception:
            return False
        return any(getattr(kk, 'name', str(kk)) == 'DSTREAM' for kk in ino.xfields.keys())
    direct_ids, excluded_keys, unbound = [], [], 0
    for oid in sorted(records):
        if oid in fork14:
            continue
        if oid in excluded:
            excluded_keys += [(oid, off) for (off, b, h) in sorted(records[oid])]
        elif has_dstream(oid):
            direct_ids.append(oid)
        else:
            unbound += len(records[oid])
    lines = [f'D {oid} {off}' for oid in direct_ids for (off, b, h) in sorted(records[oid])]
    lines += [f'C {sid} {off}' for sid in sorted(fork14) for (off, b, h) in sorted(records.get(sid, []))]
    text = '\n'.join(lines) + '\n'
    print('direct_keys', sum(1 for l in lines if l.startswith('D')),
          'codec14_keys', sum(1 for l in lines if l.startswith('C')),
          'excluded_keys', len(excluded_keys), 'unbound', unbound)
    print('scope_sha256', hashlib.sha256(text.encode()).hexdigest())
    if out_path:
        with open(out_path, 'w') as fh:
            fh.write(text)
        ex_text = '\n'.join(f'X {oid} {off}' for oid, off in excluded_keys) + ('\n' if excluded_keys else '')
        with open(out_path + '.excluded', 'w') as fh:
            fh.write(ex_text)
        print('excluded_sha256', hashlib.sha256(ex_text.encode()).hexdigest())
