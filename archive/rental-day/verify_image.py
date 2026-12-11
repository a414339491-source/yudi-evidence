#!/usr/bin/env python3
"""Read-back verifier for candidate images written by image_writer.py (stdlib only).
Checks: GPT header+entry CRCs, partition bounds/non-overlap, ESP FAT32 walk with
per-file SHA-256 against expected values."""
import hashlib, struct, sys, zlib

S = 512
def main(path, expect):
    img = open(path, 'rb').read()
    assert img[510:512] == b'\x55\xaa', 'MBR signature'
    hdr = img[S:S + 92]
    assert hdr[0:8] == b'EFI PART', 'GPT signature'
    hcrc, = struct.unpack_from('<I', hdr, 16)
    h0 = bytearray(hdr); struct.pack_into('<I', h0, 16, 0)
    assert zlib.crc32(h0) & 0xFFFFFFFF == hcrc, 'GPT header CRC'
    nent, esz = struct.unpack_from('<II', hdr, 80)
    elba, = struct.unpack_from('<Q', hdr, 72)
    entries = img[elba * S:elba * S + nent * esz]
    ecrc, = struct.unpack_from('<I', hdr, 88)
    assert zlib.crc32(entries) & 0xFFFFFFFF == ecrc, 'GPT entries CRC'
    parts = []
    for i in range(nent):
        e = entries[i * esz:(i + 1) * esz]
        if e[0:16] == bytes(16): continue
        first, last = struct.unpack_from('<QQ', e, 32)
        name = e[56:128].decode('utf-16-le').rstrip('\x00')
        parts.append((name, first, last))
    spans = sorted((f, l) for _, f, l in parts)
    for (f1, l1), (f2, l2) in zip(spans, spans[1:]):
        assert l1 < f2, f'overlap {f1}-{l1} vs {f2}-{l2}'
    print('partitions:', ', '.join(f'{n}@{f}-{l}' for n, f, l in parts))
    # FAT32 walk of partition 1
    esp_first = parts[0][1]
    bs = img[esp_first * S:esp_first * S + S]
    bps, = struct.unpack_from('<H', bs, 11); spc = bs[13]
    reserved, = struct.unpack_from('<H', bs, 14); nfats = bs[16]
    fat_secs, = struct.unpack_from('<I', bs, 36)
    root_cluster, = struct.unpack_from('<I', bs, 44)
    fat_off = esp_first * S + reserved * bps
    data_off = fat_off + nfats * fat_secs * bps
    def fat(i): return struct.unpack_from('<I', img, fat_off + i * 4)[0] & 0x0FFFFFFF
    def chain(c):
        out = []
        while 2 <= c < 0x0FFFFFF8:
            out.append(c); c = fat(c)
        return out
    def read_cluster(c): return img[data_off + (c - 2) * bps * spc: data_off + (c - 1) * bps * spc]
    found = {}
    def walk(cluster, prefix):
        raw = b''.join(read_cluster(c) for c in chain(cluster))
        lfn_parts = {}
        for off in range(0, len(raw), 32):
            e = raw[off:off + 32]
            if e[0] == 0x00: return
            if e[0] == 0xE5: continue
            if e[11] == 0x0F:
                seq = e[0] & 0x1F
                chars = e[1:11] + e[14:26] + e[28:32]
                lfn_parts[seq] = chars.decode('utf-16-le', 'ignore')
                continue
            if lfn_parts:
                fn = ''.join(lfn_parts[k] for k in sorted(lfn_parts)).split('\x00')[0]
                lfn_parts = {}
            else:
                name = e[0:8].decode().strip(); ext = e[8:11].decode().strip()
                fn = name + ('.' + ext if ext else '')
            if fn in ('.', '..'): continue
            cl = (struct.unpack_from('<H', e, 20)[0] << 16) | struct.unpack_from('<H', e, 26)[0]
            size, = struct.unpack_from('<I', e, 28)
            path = prefix + fn
            if e[11] & 0x10: walk(cl, path + '/')
            else:
                data = b''.join(read_cluster(c) for c in chain(cl))[:size]
                found[path] = hashlib.sha256(data).hexdigest()
    walk(root_cluster, '')
    for path, want in expect.items():
        got = found.get(path)
        assert got == want, f'{path}: got {got} want {want}'
        print(f'file OK {path} sha256 {got[:16]}…')
    print('VERIFY PASSED')

if __name__ == '__main__':
    path = sys.argv[1]
    expect = {}
    for kv in sys.argv[2:]:
        k, v = kv.split('=', 1); expect[k] = v
    main(path, expect)
