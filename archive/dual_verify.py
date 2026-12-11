"""Dual-group APFS FILE_INFO verifier: direct extents + decmpfs codec 14.

One script for AppOS self-proof / speed passes and the SystemOS target
run. Single process, serial. Read-only input. Resumable progress file
written outside the image (atomic replace). The whole-image SHA-384 is
computed exactly once, at the end of a complete run, timed separately;
resume checks use only the light identity (size, mtime, volume UUID,
xid, script/decoder hashes, cursor).
"""
import argparse, collections, hashlib, json, os, sys, time
from ctypes import CDLL, c_size_t, c_int, c_void_p, POINTER, byref, create_string_buffer
from struct import unpack_from
from uuid import UUID
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.cursor import Cursor
from dissect.apfs.util import parse_fs_object_key

BSIZE = 4096
SEG = {'read': 0.0, 'decode': 0.0, 'hash': 0.0, 'traversal': 0.0}

class StopError(Exception):
    """Uncalibrated type/layout: stop the run, keep evidence."""

class UnsupportedStop(StopError):
    """Uncalibrated type/layout stop: result class is unsupported."""

class DecodeError(Exception):
    """Known layout, but the decoder failed or produced short output."""

def need(ok, msg):
    if not ok:
        raise StopError(msg)

def uneed(ok, msg):
    if not ok:
        raise UnsupportedStop(msg)

def cdecode(chunk, expected, func, eid):
    if chunk[0] & 15 == 15:
        return chunk[1:]
    if not chunk.startswith(b'ZBM\x09'):
        raise UnsupportedStop(f'unknown bitmap chunk prefix {eid}')
    dest = create_string_buffer(expected)
    srcb = create_string_buffer(chunk)
    n = c_size_t(0)
    _t = time.perf_counter()
    ret = func(dest, expected, srcb, len(chunk), byref(n))
    SEG['decode'] += time.perf_counter() - _t
    if ret != 0 or n.value != expected:
        raise DecodeError(f'libzbitmap result {ret}, {n.value}, expected {expected}, entry {eid}')
    if len(dest.raw) != expected:
        raise DecodeError(f'wrong decoded length {len(dest.raw)}, expected {expected}, entry {eid}')
    return dest.raw

def sha256_file(path):
    with open(path, 'rb') as fh:
        return hashlib.file_digest(fh, 'sha256').hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dmg')
    ap.add_argument('--expect-uuid', required=True)
    ap.add_argument('--progress', required=True)
    ap.add_argument('--decoder', default='./libzbitmap.so')
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--negatives', action='store_true')
    ap.add_argument('--expect-total', type=int, default=None)
    ap.add_argument('--exclude-streams', default='',
                    help='comma-separated stream ids to exclude from the direct group')
    ap.add_argument('--keys-out', default=None,
                    help='write per-record results (group stream offset status) to this file')
    args = ap.parse_args()

    import dissect.apfs as _da
    config = {'script_sha256': sha256_file(os.path.abspath(__file__)),
              'decoder_sha256': sha256_file(args.decoder),
              'dissect_apfs_version': getattr(_da, '__version__', 'unknown'),
              'processes': 1}
    st = os.stat(args.dmg)
    light = {'path': os.path.abspath(args.dmg), 'size': st.st_size,
             'mtime_ns': st.st_mtime_ns, 'volume_uuid': args.expect_uuid}

    prog = None
    if args.resume:
        with open(args.progress) as fh:
            prog = json.load(fh)
        need(prog['light'] == light, 'input light identity changed; resume refused')
        need(prog['config'] == config, 'tool config changed; resume refused')
        need(not prog.get('done'), 'run already complete')
    counts = (prog or {}).get('counts', {'direct': {'match': 0, 'mismatch': 0, 'decode_error': 0, 'unsupported': 0},
                                         'codec14': {'match': 0, 'mismatch': 0, 'decode_error': 0, 'unsupported': 0}})
    for g in counts:
        counts[g].setdefault('decode_error', 0)
        counts[g].setdefault('unsupported', 0)
    decode_reasons = (prog or {}).get('decode_reasons', [])
    if prog and prog.get('segments'):
        for _k, _v in prog['segments'].items():
            if _k in SEG:
                SEG[_k] = float(_v)
    byt = (prog or {}).get('bytes', {'direct_actual': 0, 'direct_logical': 0,
                                     'codec14_decoded': 0, 'codec14_logical': 0,
                                     'codec14_input_chunks': 0, 'codec14_fork_read': 0})
    byt.setdefault('codec14_input_chunks', 0)
    byt.setdefault('codec14_fork_read', 0)
    decoded_streams = set((prog or {}).get('decoded_streams', []))
    cursor = (prog or {}).get('cursor')
    elapsed_prior = (prog or {}).get('verify_seconds', 0.0)
    xid_seen = (prog or {}).get('xid')

    state_extra = {}
    def save_progress(done=False, stopped=None, verify_seconds=0.0):
        state = {'light': light, 'config': config, 'xid': state_extra.get('xid', xid_seen),
                 'cursor': cursor, 'counts': counts, 'bytes': byt,
                 'decoded_streams': sorted(decoded_streams),
                 'decode_reasons': decode_reasons[:10],
                 'segments': dict(SEG),
                 'verify_seconds': elapsed_prior + verify_seconds,
                 'done': done, 'stopped_reason': stopped}
        tmp = args.progress + '.tmp'
        with open(tmp, 'w') as fh:
            json.dump(state, fh, indent=1, sort_keys=True)
        os.replace(tmp, args.progress)

    func = CDLL(args.decoder).zbm_decompress
    func.argtypes = [c_void_p, c_size_t, c_void_p, c_size_t, POINTER(c_size_t)]
    func.restype = c_int

    t0 = time.monotonic()
    stopped = None
    unsupported_flag = [False]
    negatives = {}
    excluded_records = 0
    unbound_records = 0
    try:
        with open(args.dmg, 'rb') as f:
            a = APFS(f)
            v, = a.volumes
            need(a.block_size == BSIZE, 'block size is not 4096')
            need(bytes(v.object.apfs_vol_uuid) == UUID(args.expect_uuid).bytes, 'volume UUID mismatch')
            need(not v.is_encrypted, 'volume is encrypted')
            xid = getattr(v, 'xid', None)
            if xid is None:
                xid = getattr(getattr(v, 'superblock', None), 'apfs_checkpoint_xid', None)
            state_extra['xid'] = xid
            if args.resume:
                need(xid_seen == xid, 'volume xid changed; resume refused')

            _tw = time.perf_counter()
            codec = {}
            fork = {}
            records = collections.defaultdict(list)
            for k, b in v.cursor().walk():
                oid, tp = parse_fs_object_key(k)
                tp = int(tp)
                if tp == 4:
                    x = XAttr(None, k, b)
                    if x.name == 'com.apple.decmpfs':
                        uneed(c_apfs.XATTR.DATA_STREAM not in x.flags, 'external decmpfs header is unsupported')
                        h = c_apfs.decmpfs_header(x.value.xdata)
                        uneed(h.magic.to_bytes(4, 'big') == c_apfs.DECMPFS_MAGIC, 'invalid decmpfs header')
                        codec[oid] = (int(h.algorithm), int(h.uncompressed_size))
                    elif x.name == 'com.apple.ResourceFork' and c_apfs.XATTR.DATA_STREAM in x.flags:
                        ds = c_apfs.j_xattr_dstream(x.value.xdata)
                        fork[oid] = (int(ds.xattr_obj_id), int(ds.dstream.size))
                elif tp == 13:
                    uneed(len(k) == 16 and len(b) == 35 and k[15] == 1 and b[2] == 32,
                          f'unsupported FILE_INFO layout at oid {oid}')
                    off = int.from_bytes(k[8:15], 'little')
                    blocks = unpack_from('<H', b)[0]
                    uneed(off % BSIZE == 0 and 0 < blocks <= 4, f'unsupported coverage at oid {oid}')
                    records[oid].append((off, blocks, b[3:]))
            ext = collections.defaultdict(list)
            for k, b in Cursor(v.fext_tree).walk():
                x = c_apfs.fext_tree_key(k)
                y = c_apfs.fext_tree_val(b)
                ext[int(x.private_id)].append((int(x.logical_addr), int(y.phys_block_num),
                                               int(y.len_and_flags & c_apfs.J_FILE_EXTENT_LEN_MASK)))
            SEG['traversal'] += time.perf_counter() - _tw

            fork14 = {}
            for inode_oid, (alg, usize) in codec.items():
                if alg == 14:
                    need(inode_oid in fork, f'codec14 inode {inode_oid} lacks ResourceFork stream')
                    fork14[fork[inode_oid][0]] = (inode_oid, usize, fork[inode_oid][1])
                elif inode_oid in fork:
                    raise UnsupportedStop(f'decmpfs algorithm {alg} with fork stream is uncalibrated (inode {inode_oid})')
            excluded_ids = {int(x) for x in args.exclude_streams.split(',') if x.strip()}
            def has_dstream(sid):
                try:
                    ino = v.inode(sid)
                except Exception:
                    return False
                return any(getattr(kk, 'name', str(kk)) == 'DSTREAM' for kk in ino.xfields.keys())
            direct_ids = []
            excluded_records = 0
            unbound_records = 0
            for oid in sorted(records):
                if oid in fork14:
                    continue
                if oid in excluded_ids:
                    excluded_records += len(records[oid])
                elif has_dstream(oid):
                    direct_ids.append(oid)
                else:
                    unbound_records += len(records[oid])

            def read_span(stream, start, length):
                out = bytearray(length)
                actual = 0
                for logical, physical, span in sorted(ext.get(stream, [])):
                    lo = max(logical, start)
                    hi = min(logical + span, start + length)
                    if lo < hi:
                        need(physical > 0, f'extent with physical block 0 in stream {stream}')
                        _t = time.perf_counter()
                        f.seek(physical * BSIZE + (lo - logical))
                        data = f.read(hi - lo)
                        SEG['read'] += time.perf_counter() - _t
                        need(len(data) == hi - lo, f'short read in stream {stream}')
                        out[lo - start:hi - start] = data
                        actual += hi - lo
                return bytes(out), actual

            def decode_fork(sid):
                inode_oid, usize, fsz = fork14[sid]
                raw, _act = read_span(sid, 0, fsz)
                need(len(raw) == fsz, f'short resource fork stream {sid}')
                count = (usize + 65535) // 65536
                header = 4 * (count + 1)
                need(len(raw) > header, f'short chunk table stream {sid}')
                offsets = unpack_from('<' + 'I' * (count + 1), raw)
                need(offsets[0] >= header and offsets[-1] <= len(raw)
                     and all(s < e for s, e in zip(offsets, offsets[1:])),
                     f'invalid chunk table stream {sid}')
                byt['codec14_fork_read'] += fsz
                byt['codec14_input_chunks'] += sum(e - s for s, e in zip(offsets, offsets[1:]))
                plain = b''.join(cdecode(raw[s:e], min(65536, usize - n * 65536), func, (sid, n))
                                 for n, (s, e) in enumerate(zip(offsets, offsets[1:])))
                if len(plain) != usize:
                    raise DecodeError(f'bad decoded length stream {sid}: {len(plain)} != {usize}')
                return plain

            # Deterministic work order: direct records by (oid, off), then
            # codec14 grouped by stream (decode once per stream per run).
            direct_work = [(oid, off, blocks, wanted) for oid in direct_ids
                           for (off, blocks, wanted) in sorted(records[oid])]
            codec_streams = [(sid, sorted(records.get(sid, []))) for sid in sorted(fork14)
                             if records.get(sid)]
            scope_lines = [f'D {oid} {off}' for oid, off, blocks, wanted in direct_work]
            scope_lines += [f'C {sid} {off}' for sid, recs in codec_streams
                            for (off, blocks, wanted) in recs]
            state_extra['scope_sha256'] = hashlib.sha256(
                ('\n'.join(scope_lines) + '\n').encode()).hexdigest()
            state_extra['scope_direct_keys'] = len(direct_work)
            state_extra['scope_codec14_keys'] = sum(len(r) for _, r in codec_streams)
            kf = open(args.keys_out, 'a' if args.resume else 'w') if args.keys_out else None

            def after_cursor(group, oid, off):
                if cursor is None:
                    return True
                cg, coid, coff = cursor
                if group != cg:
                    return group == 'codec14' and cg == 'direct'
                return (oid, off) > (coid, coff)

            since_save = 0
            try:
                for oid, off, blocks, wanted in direct_work:
                    if not after_cursor('direct', oid, off):
                        continue
                    if not ext.get(oid):
                        raise UnsupportedStop(f'direct stream {oid} has no extents (inline/unknown layout)')
                    cov = blocks * BSIZE
                    data, actual = read_span(oid, off, cov)
                    byt['direct_actual'] += actual
                    byt['direct_logical'] += cov
                    _t = time.perf_counter()
                    ok = hashlib.sha256(data).digest() == wanted
                    SEG['hash'] += time.perf_counter() - _t
                    counts['direct']['match' if ok else 'mismatch'] += 1
                    if kf:
                        kf.write(f'D {oid} {off} {"match" if ok else "mismatch"}\n')
                    cursor = ['direct', oid, off]
                    since_save += 1
                    if since_save >= 200:
                        save_progress(verify_seconds=time.monotonic() - t0)
                        since_save = 0
                for sid, recs in codec_streams:
                    pending = [(off, blocks, wanted) for (off, blocks, wanted) in recs
                               if after_cursor('codec14', sid, off)]
                    if not pending:
                        continue
                    try:
                        plain = decode_fork(sid)
                    except DecodeError as e:
                        decode_reasons.append({'stream': sid, 'reason': str(e)})
                        for off, blocks, wanted in pending:
                            byt['codec14_logical'] += blocks * BSIZE
                            counts['codec14']['decode_error'] += 1
                            if kf:
                                kf.write(f'C {sid} {off} decode_error\n')
                            cursor = ['codec14', sid, off]
                        continue
                    if sid not in decoded_streams:
                        byt['codec14_decoded'] += len(plain)
                        decoded_streams.add(sid)
                    for off, blocks, wanted in pending:
                        cov = blocks * BSIZE
                        byt['codec14_logical'] += cov
                        _t = time.perf_counter()
                        ok = hashlib.sha256(plain[off:off + cov].ljust(cov, b'\0')).digest() == wanted
                        SEG['hash'] += time.perf_counter() - _t
                        counts['codec14']['match' if ok else 'mismatch'] += 1
                        if kf:
                            kf.write(f'C {sid} {off} {"match" if ok else "mismatch"}\n')
                        cursor = ['codec14', sid, off]
                        since_save += 1
                        if since_save >= 200:
                            save_progress(verify_seconds=time.monotonic() - t0)
                            since_save = 0
            except StopError as e:
                stopped = str(e)
                if isinstance(e, UnsupportedStop):
                    unsupported_flag[0] = True
            verify_seconds = time.monotonic() - t0
            if kf:
                kf.flush()
                kf.close()

            if args.negatives and not stopped:
                picked = None
                for oid, off, blocks, wanted in direct_work:
                    data, actual = read_span(oid, off, blocks * BSIZE)
                    if actual > 0:
                        picked = (oid, off, blocks, wanted, data)
                        break
                need(picked is not None, 'no direct extent bytes for negative')
                oid, off, blocks, wanted, data = picked
                bad = bytearray(data)
                bad[0] ^= 1
                negatives['direct'] = {'rejected': hashlib.sha256(bytes(bad)).digest() != wanted,
                                       'mechanism': 'hash_mismatch'}
                sid, recs = codec_streams[0]
                plain = decode_fork(sid)
                off, blocks, wanted = recs[0]
                seg = bytearray(plain[off:off + blocks * BSIZE].ljust(blocks * BSIZE, b'\0'))
                seg[0] ^= 1
                negatives['codec14'] = {'rejected': hashlib.sha256(bytes(seg)).digest() != wanted,
                                        'mechanism': 'hash_mismatch'}

    except StopError as e:
        stopped = str(e)
        if isinstance(e, UnsupportedStop):
            unsupported_flag[0] = True
        verify_seconds = time.monotonic() - t0
    complete = stopped is None
    final_sha384 = None
    final_seconds = None
    if complete:
        t1 = time.monotonic()
        with open(args.dmg, 'rb') as fh:
            final_sha384 = hashlib.file_digest(fh, 'sha384').hexdigest()
        final_seconds = time.monotonic() - t1
    save_progress(done=complete, stopped=stopped, verify_seconds=verify_seconds)
    _seg_sum = SEG['read'] + SEG['decode'] + SEG['hash'] + SEG['traversal']
    out = {'counts': counts, 'bytes': byt, 'negatives': negatives,
           'decode_reasons': decode_reasons[:10],
           'segments': {k: round(v, 4) for k, v in SEG.items()},
           'segment_residual': round((elapsed_prior + verify_seconds) - _seg_sum, 4),
           'verify_seconds': round(elapsed_prior + verify_seconds, 4),
           'final_sha384': final_sha384,
           'final_sha384_seconds': None if final_seconds is None else round(final_seconds, 4),
           'excluded_records': excluded_records, 'unbound_records': unbound_records,
           'scope_sha256': state_extra.get('scope_sha256'),
           'scope_direct_keys': state_extra.get('scope_direct_keys'),
           'scope_codec14_keys': state_extra.get('scope_codec14_keys'),
           'stopped_reason': stopped, 'unsupported_stop': unsupported_flag[0],
           'complete': complete,
           'light': light, 'xid': state_extra.get('xid'), 'config': config}
    failures = sum(c['mismatch'] + c['decode_error'] + c['unsupported'] for c in counts.values())
    failures += out.get('unbound_records', 0)
    negatives_ok = all(n.get('rejected') for n in negatives.values()) if negatives else True
    total_match = sum(c['match'] for c in counts.values())
    count_ok = (args.expect_total is None) or (total_match == args.expect_total)
    out['failures'] = failures
    out['negatives_ok'] = negatives_ok
    out['expect_total'] = args.expect_total
    out['count_ok'] = count_ok
    print(json.dumps(out, indent=2))
    if stopped is not None:
        return 2
    if failures or not negatives_ok or not count_ok:
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
