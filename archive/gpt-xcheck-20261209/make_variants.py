#!/usr/bin/env python3
"""Build the two semantic-mutation control images for the GPT cross-check
(NEW file; the frozen image_writer.py / verify_image.py are untouched and the
baseline image is only read).

Target partition: the trailing data partition 'SystemOS' (entry #3) — the
sample layout has no partition literally named 'userdata'; SystemOS is the
last data partition and is used as the userdata-role target (documented in
RESULTS.md).

Variant A: ONLY the target's partition type GUID is changed
  [REDACTED] (Linux filesystem) ->
  [REDACTED] (Microsoft basic data).
Variant B: ONLY the target's attribute field is changed 0 -> bit 0
  (GPT Attribute bit 0, "Required Partition", UEFI 2.10 sec. 5.3.3).

Both variants: the identical change is applied to the primary AND backup
entry arrays; the partition-entry-array CRC32 is recomputed over the full
128x128 array and written into both headers; each header's CRC32 is then
recomputed per spec (CRC field zeroed, over HeaderSize bytes). Sector
placement mirrors the frozen writer exactly (including its backup-array
placement), so baseline/A/B differ ONLY in the intended semantic field and
the CRC fields that legitimately follow from it — enforced by a byte-diff
audit at the end."""
import hashlib, struct, sys, uuid, zlib

S = 512
NEW_TYPE = uuid.UUID('[REDACTED]')
NEW_ATTRS = 1  # bit 0: Required Partition

def main(base_path, out_a, out_b):
    img = open(base_path, 'rb').read()
    total = len(img) // S
    phdr = img[S:2 * S]
    elba, = struct.unpack_from('<Q', phdr, 72)
    nent, esz, ecrc0 = struct.unpack_from('<III', phdr, 80)
    hsize, = struct.unpack_from('<I', phdr, 12)
    bhdr = img[(total - 1) * S:total * S]
    belba, = struct.unpack_from('<Q', bhdr, 72)
    array = bytearray(img[elba * S:elba * S + nent * esz])
    assert zlib.crc32(array) & 0xFFFFFFFF == ecrc0, 'baseline primary array CRC'
    # locate target entry by name
    tgt = None
    for i in range(nent):
        e = array[i * esz:(i + 1) * esz]
        if e[0:16] == bytes(16):
            continue
        if e[56:128].decode('utf-16-le').rstrip('\x00') == 'SystemOS':
            tgt = i
    assert tgt is not None, 'SystemOS entry not found'
    off = tgt * esz
    old_type = str(uuid.UUID(bytes_le=bytes(array[off:off + 16]))).upper()
    old_attrs, = struct.unpack_from('<Q', array, off + 48)
    print(f'target entry #{tgt + 1} SystemOS: type={old_type} attrs=0x{old_attrs:x}')

    def build(mutate, label):
        arr = bytearray(array)
        mutate(arr)
        ecrc = zlib.crc32(arr) & 0xFFFFFFFF
        hdrs = {hlba: bytearray(img[hlba * S:hlba * S + hsize]) for hlba in (1, total - 1)}
        out = bytearray(img)
        out[elba * S:elba * S + len(arr)] = arr          # primary array
        out[belba * S:belba * S + len(arr)] = arr        # backup array (writer placement)
        for hlba, h in hdrs.items():                     # both headers, written last
            struct.pack_into('<I', h, 88, ecrc)
            struct.pack_into('<I', h, 16, 0)
            struct.pack_into('<I', h, 16, zlib.crc32(h) & 0xFFFFFFFF)
            out[hlba * S:hlba * S + hsize] = h
        # byte-diff audit: differences allowed only in the mutated entry
        # field (both arrays) + entries-CRC and header-CRC fields (both hdrs)
        allowed = []
        for base in (elba * S, belba * S):
            allowed.append((base + off + foff, base + off + foff + flen))
        for hlba in (1, total - 1):
            allowed.append((hlba * S + 16, hlba * S + 20))
            allowed.append((hlba * S + 88, hlba * S + 92))
        diffs = [i for i in range(len(img)) if out[i] != img[i]]
        bad = [i for i in diffs if not any(a <= i < b for a, b in allowed)]
        assert not bad, f'{label}: {len(bad)} diffs outside allowed regions, first at {bad[0]}'
        print(f'{label}: {len(diffs)} bytes differ from baseline, all inside allowed regions')
        return bytes(out)

    def mut_a(arr):
        arr[off:off + 16] = NEW_TYPE.bytes_le
    def mut_b(arr):
        struct.pack_into('<Q', arr, off + 48, NEW_ATTRS)

    # allowed field window differs per variant; set via closure globals
    global foff, flen
    foff, flen = 0, 16
    a = build(mut_a, 'A type-GUID')
    open(out_a, 'wb').write(a)
    print(f'A sha256 {hashlib.sha256(a).hexdigest()}')
    foff, flen = 48, 8
    b = build(mut_b, 'B attributes')
    open(out_b, 'wb').write(b)
    print(f'B sha256 {hashlib.sha256(b).hexdigest()}')

foff = flen = 0
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
