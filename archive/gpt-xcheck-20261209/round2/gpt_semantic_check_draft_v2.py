#!/usr/bin/env python3
"""DRAFT v2 — 未入账 / NOT BOOKED. Semantic GPT checker, second draft.

Supersedes gpt_semantic_check_draft.py (kept unchanged) per Dot 7541310038.
The v1 draft compared partition type GUIDs / attributes against an expected
manifest but performed NO structural validation of its own — it would happily
"pass" an image whose GPT was structurally broken (as the old sample
baseline was: backup entry array overlapped the backup header and its CRC
did not match the stored bytes).

This v2 draft adds a structural pre-pass, run BEFORE any field comparison:
  * both headers present with 'EFI PART' signature;
  * header CRC32 valid for BOTH headers (CRC field zeroed, over HeaderSize);
  * partition-entry-array CRC32 valid for BOTH headers;
  * primary and backup entry arrays byte-identical;
  * neither entry array overlaps its own header sector (in particular the
    backup array must end at or before the backup header LBA);
  * every real partition lies inside [FirstUsableLBA, LastUsableLBA] and
    partitions do not overlap each other.
Any structural failure prints 'STRUCTURAL ERROR: ...' and exits 2 without
doing the semantic comparison. Semantic mismatches exit 1, full pass exits
0 — same field rules and manifest format as the v1 draft.
Stdlib only. Draft proposal — NOT adopted into the booked toolchain."""
import json, struct, sys, uuid, zlib

S = 512

def load_header(img, hlba, label, errs):
    total = len(img) // S
    if hlba < 0 or hlba >= total:
        errs.append(f'{label}: header LBA {hlba} out of range')
        return None
    hdr = img[hlba * S:(hlba + 1) * S]
    if hdr[0:8] != b'EFI PART':
        errs.append(f'{label}: bad GPT signature')
        return None
    hsize, = struct.unpack_from('<I', hdr, 12)
    hcrc, = struct.unpack_from('<I', hdr, 16)
    h0 = bytearray(hdr[:hsize]); struct.pack_into('<I', h0, 16, 0)
    if (zlib.crc32(h0) & 0xFFFFFFFF) != hcrc:
        errs.append(f'{label}: header CRC mismatch')
    my_lba, alt_lba, first_use, last_use = struct.unpack_from('<QQQQ', hdr, 24)
    if my_lba != hlba:
        errs.append(f'{label}: MyLBA {my_lba} != header location {hlba}')
    elba, = struct.unpack_from('<Q', hdr, 72)
    nent, esz, ecrc = struct.unpack_from('<III', hdr, 80)
    array_secs = (nent * esz) // S
    if elba < 1 or elba + array_secs > total:
        errs.append(f'{label}: entry array LBA range [{elba}, {elba + array_secs}) out of disk')
        entries = b''
    else:
        if elba <= hlba < elba + array_secs:
            errs.append(f'{label}: entry array overlaps its header sector (LBA {hlba})')
        entries = img[elba * S:elba * S + nent * esz]
        if (zlib.crc32(entries) & 0xFFFFFFFF) != ecrc:
            errs.append(f'{label}: partition entry array CRC mismatch')
    return {'entries': entries, 'first_use': first_use, 'last_use': last_use,
            'nent': nent, 'esz': esz}

def parse_parts(entries, nent, esz):
    parts = {}
    ranges = []
    for i in range(nent):
        e = entries[i * esz:(i + 1) * esz]
        if e[0:16] == bytes(16):
            continue
        first, last, attrs = struct.unpack_from('<QQQ', e, 32)
        name = e[56:128].decode('utf-16-le').rstrip('\x00')
        parts[name] = (str(uuid.UUID(bytes_le=e[0:16])).upper(), attrs)
        ranges.append((first, last, name))
    return parts, ranges

def main(image, manifest_path):
    img = open(image, 'rb').read()
    total = len(img) // S
    errs = []
    p = load_header(img, 1, 'primary', errs)
    b = load_header(img, total - 1, 'backup', errs)
    parts = {}
    if p and b:
        if p['entries'] != b['entries']:
            errs.append('primary/backup entry arrays differ')
        parts, ranges = parse_parts(p['entries'], p['nent'], p['esz'])
        prev_end = None
        for first, last, name in sorted(ranges):
            if first < p['first_use'] or last > p['last_use']:
                errs.append(f'partition {name!r} LBA range {first}-{last} outside usable '
                            f"[{p['first_use']}, {p['last_use']}]")
            if prev_end is not None and first <= prev_end:
                errs.append(f'partition {name!r} overlaps the previous partition')
            prev_end = max(prev_end if prev_end is not None else 0, last)
    if errs:
        for e in errs:
            print(f'STRUCTURAL ERROR: {e}')
        print(f'STRUCTURAL CHECK FAILED ({len(errs)} error(s)) — semantic comparison not run')
        return 2
    expect = {m['name']: (m['type_guid'].upper(), int(m['attributes']))
              for m in json.load(open(manifest_path))}
    bad = 0
    for name, (tg, at) in expect.items():
        if name not in parts:
            print(f'MISSING partition {name!r}'); bad += 1; continue
        gtg, gat = parts[name]
        if gtg != tg:
            print(f'TYPE GUID MISMATCH {name!r}: got {gtg} want {tg}'); bad += 1
        if gat != at:
            print(f'ATTRIBUTES MISMATCH {name!r}: got 0x{gat:016x} want 0x{at:016x}'); bad += 1
    for name in parts:
        if name not in expect:
            print(f'UNEXPECTED partition {name!r}'); bad += 1
    if bad:
        print(f'SEMANTIC CHECK FAILED ({bad} mismatch(es))')
        return 1
    print('STRUCTURAL CHECK PASSED')
    print('SEMANTIC CHECK PASSED')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
