#!/usr/bin/env python3
"""Sector-level diff between the joint-check product and the unfixed v2
product (gate-positive.img), both built from the same work-pos inputs.
New file for the 2026-12-09 joint check; read-only on both images.

Reports: size equality; partition tables (name/type/first/last/attrs) parsed
from each primary GPT and whether they are identical; byte equality of every
partition payload range; and the exact differing-sector ranges of the whole
image, so the difference can be shown to be confined to the GPT layout zone.
"""
import struct, sys, uuid

S = 512

def parts(img):
    nent, esz = struct.unpack_from('<II', img, 1 * S + 80)
    out = []
    entries = img[2 * S:2 * S + nent * esz]
    for i in range(nent):
        e = entries[i * esz:(i + 1) * esz]
        if e[0:16] == bytes(16):
            continue
        first, last, attrs = struct.unpack_from('<QQQ', e, 32)
        name = e[56:128].decode('utf-16-le').rstrip('\x00')
        out.append((name, str(uuid.UUID(bytes_le=e[0:16])).upper(),
                    str(uuid.UUID(bytes_le=e[16:32])).upper(), first, last, attrs))
    return out

def ranges(secs):
    if not secs:
        return []
    out = []
    start = prev = secs[0]
    for s in secs[1:]:
        if s == prev + 1:
            prev = s
        else:
            out.append((start, prev)); start = prev = s
    out.append((start, prev))
    return out

def main(a_path, b_path):
    a = open(a_path, 'rb').read()
    b = open(b_path, 'rb').read()
    total = len(a) // S
    print(f'A (joint, layout-fix): {a_path} {len(a)} bytes')
    print(f'B (unfixed v2):        {b_path} {len(b)} bytes')
    print(f'same size: {len(a) == len(b)}')
    pa, pb = parts(a), parts(b)
    print(f'partition tables identical (name/type/unique/first/last/attrs): {pa == pb}')
    for p in pa:
        print(f'  P {p[0]!r} type={p[1]} lba={p[3]}-{p[4]} attrs=0x{p[5]:016x}')
    for (name, _t, _u, first, last, _at) in pa:
        same = a[first * S:(last + 1) * S] == b[first * S:(last + 1) * S]
        print(f'payload bytes identical [{name} LBA {first}-{last}]: {same}')
    diff_secs = [i for i in range(total)
                 if a[i * S:(i + 1) * S] != b[i * S:(i + 1) * S]]
    nbytes = sum(1 for i in range(len(a)) if a[i] != b[i])
    print(f'differing sectors: {len(diff_secs)} of {total}; differing bytes total: {nbytes}')
    for s, e in ranges(diff_secs):
        print(f'  differing LBA range {s}-{e} (byte {s * S}-{(e + 1) * S - 1}); '
              f'distance from end: total-{total - s} .. total-{total - e}')
    outside = [s for s in diff_secs if s < total - 34]
    print(f'differing sectors outside the trailing 34-sector GPT zone: {len(outside)}')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
