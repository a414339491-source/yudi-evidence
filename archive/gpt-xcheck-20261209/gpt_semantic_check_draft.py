#!/usr/bin/env python3
"""DRAFT — 未入账 / NOT BOOKED. Semantic GPT checker draft for the offline
partition cross-check (Dot 7541196515: "新补丁另立，冻结件不动").

Unlike the frozen verify_image.py (which checks CRCs, overlap and ESP file
hashes only, and never reads partition type GUIDs or attribute fields), this
draft compares every partition's type GUID and attribute field against an
expected manifest (JSON: [{"name": ..., "type_guid": ..., "attributes": int}]).
Exit 0 = all match; exit 1 = at least one semantic mismatch (printed).
Primary GPT only; stdlib only. This file is a draft proposal — it has NOT
been adopted into the booked toolchain."""
import json, struct, sys, uuid

S = 512

def load_parts(path):
    img = open(path, 'rb').read()
    hdr = img[S:2 * S]
    assert hdr[0:8] == b'EFI PART', 'GPT signature'
    elba, = struct.unpack_from('<Q', hdr, 72)
    nent, esz = struct.unpack_from('<II', hdr, 80)
    parts = {}
    for i in range(nent):
        e = img[elba * S + i * esz:elba * S + (i + 1) * esz]
        if e[0:16] == bytes(16):
            continue
        attrs, = struct.unpack_from('<Q', e, 48)
        name = e[56:128].decode('utf-16-le').rstrip('\x00')
        parts[name] = (str(uuid.UUID(bytes_le=e[0:16])).upper(), attrs)
    return parts

def main(image, manifest_path):
    expect = {m['name']: (m['type_guid'].upper(), int(m['attributes']))
              for m in json.load(open(manifest_path))}
    got = load_parts(image)
    bad = 0
    for name, (tg, at) in expect.items():
        if name not in got:
            print(f'MISSING partition {name!r}'); bad += 1; continue
        gtg, gat = got[name]
        if gtg != tg:
            print(f'TYPE GUID MISMATCH {name!r}: got {gtg} want {tg}'); bad += 1
        if gat != at:
            print(f'ATTRIBUTES MISMATCH {name!r}: got 0x{gat:016x} want 0x{at:016x}'); bad += 1
    for name in got:
        if name not in expect:
            print(f'UNEXPECTED partition {name!r}'); bad += 1
    if bad:
        print(f'SEMANTIC CHECK FAILED ({bad} mismatch(es))')
        return 1
    print('SEMANTIC CHECK PASSED')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
