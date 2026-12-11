#!/usr/bin/env python3
"""Independent GPT inspector for the offline partition cross-check (NEW file, not a
frozen artifact). Parses primary + backup GPT strictly per UEFI 2.10 ch.5:
validates header CRC (over HeaderSize bytes, CRC field zeroed) and partition
entry array CRC for BOTH headers, checks primary/backup entry arrays are
byte-identical, and dumps every partition's type GUID / unique GUID / LBA
range / attributes so semantic deltas between two images can be diffed."""
import struct, sys, uuid, zlib

S = 512

def parse(img, which):
    total = len(img) // S
    hlba = 1 if which == 'primary' else total - 1
    hdr = img[hlba * S:(hlba + 1) * S]
    assert hdr[0:8] == b'EFI PART', f'{which}: bad signature'
    hsize, = struct.unpack_from('<I', hdr, 12)
    hcrc, = struct.unpack_from('<I', hdr, 16)
    h0 = bytearray(hdr[:hsize]); struct.pack_into('<I', h0, 16, 0)
    h_ok = (zlib.crc32(h0) & 0xFFFFFFFF) == hcrc
    my_lba, alt_lba, first_use, last_use = struct.unpack_from('<QQQQ', hdr, 24)
    elba, = struct.unpack_from('<Q', hdr, 72)
    nent, esz, ecrc = struct.unpack_from('<III', hdr, 80)
    entries = img[elba * S:elba * S + nent * esz]
    e_ok = (zlib.crc32(entries) & 0xFFFFFFFF) == ecrc
    parts = []
    hdr_byte0 = hlba * S
    for i in range(nent):
        e = entries[i * esz:(i + 1) * esz]
        if e[0:16] == bytes(16):
            continue
        ent_byte0 = elba * S + i * esz
        if ent_byte0 < hdr_byte0 + S and ent_byte0 + esz > hdr_byte0:
            parts.append({'index': i + 1, 'overlapped_by_header': True})
            continue
        first, last, attrs = struct.unpack_from('<QQQ', e, 32)
        name = e[56:128].decode('utf-16-le').rstrip('\x00')
        parts.append({
            'index': i + 1,
            'type_guid': str(uuid.UUID(bytes_le=e[0:16])).upper(),
            'unique_guid': str(uuid.UUID(bytes_le=e[16:32])).upper(),
            'first': first, 'last': last, 'attrs': attrs, 'name': name,
        })
    return {'which': which, 'header_crc_ok': h_ok, 'entries_crc_ok': e_ok,
            'my_lba': my_lba, 'alt_lba': alt_lba, 'entries_lba': elba,
            'nent': nent, 'esz': esz,
            'parts': parts, 'entries_raw': entries}

ATTR_BITS = {0: 'RequiredPartition', 1: 'NoBlockIOProtocol', 2: 'LegacyBIOSBootable'}

def main(path):
    img = open(path, 'rb').read()
    p = parse(img, 'primary'); b = parse(img, 'backup')
    print(f'== {path} ({len(img)} bytes, {len(img)//S} sectors)')
    for r in (p, b):
        array_secs = (r['nent'] * r['esz']) // S
        overlap = max(0, r['entries_lba'] + array_secs - (len(img)//S - 1)) if r['which'] == 'backup' else 0
        print(f"[{r['which']}] header_crc_ok={r['header_crc_ok']} entries_crc_ok={r['entries_crc_ok']} "
              f"my_lba={r['my_lba']} alt_lba={r['alt_lba']} entries_lba={r['entries_lba']}"
              + (f" OVERLAP: entry array runs {overlap} sector(s) into the backup header sector" if overlap else ""))
    print(f"primary/backup entry arrays byte-identical: {p['entries_raw'] == b['entries_raw']}")
    same_semantics = all(
        {k: v for k, v in x.items()} == {k: v for k, v in y.items()}
        for x, y in zip([q for q in p['parts'] if 'name' in q], [q for q in b['parts'] if 'name' in q]))
    print(f"primary/backup real-partition lists identical: {same_semantics}")
    for part in p['parts']:
        if 'name' not in part:
            print(f"  P{part['index']} <slot overlapped by backup header — not a real entry>")
            continue
        bits = [ATTR_BITS[k] for k in ATTR_BITS if part['attrs'] >> k & 1]
        extra = part['attrs'] & ~0b111
        desc = ','.join(bits) if bits else '-'
        if extra: desc += f' +other bits 0x{extra:x}'
        print(f"  P{part['index']} name={part['name']!r} type={part['type_guid']} "
              f"unique={part['unique_guid']} lba={part['first']}-{part['last']} "
              f"attrs=0x{part['attrs']:016x} ({desc})")

if __name__ == '__main__':
    main(sys.argv[1])
