#!/usr/bin/env python3
"""Synthetic GPT disk for QEMU only: one blank basic-data partition.
Unique GUIDs are obvious fakes (deadbeef...) so the checker can prove the
probe's DevicePath skeleton never prints the HD-node GUID payload."""
import struct, sys, uuid, zlib
path, mib = sys.argv[1], int(sys.argv[2])
sec = 512; total = mib * 1024 * 1024 // sec
img = bytearray(total * sec)
# protective MBR
img[446 + 4] = 0xEE
struct.pack_into("<II", img, 446 + 8, 1, min(total - 1, 0xFFFFFFFF))
img[510:512] = b"\x55\xaa"
first, last = 2048, total - 34
entry = struct.pack("<16s16sQQQ72s",
    uuid.UUID("[REDACTED]").bytes_le,  # basic data type
    uuid.UUID("[REDACTED]").bytes_le,  # FAKE unique
    first, last, 0, "g-synth".encode("utf-16-le").ljust(72, b"\0"))
entries = entry.ljust(128 * 128, b"\0")
def header(my, alt, ent_lba):
    h = struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x10000, 92, 0, 0,
        my, alt, 34, total - 34,
        uuid.UUID("[REDACTED]").bytes_le,
        ent_lba, 128, 128, zlib.crc32(entries))
    h = h[:16] + struct.pack("<I", zlib.crc32(h.ljust(92, b"\0"))) + h[20:]
    return h.ljust(sec, b"\0")
img[sec:2*sec] = header(1, total - 1, 2)
img[2*sec:2*sec+len(entries)] = entries
img[(total-33)*sec:(total-33)*sec+len(entries)] = entries
img[(total-1)*sec:total*sec] = header(total - 1, 1, total - 33)
open(path, "wb").write(img)
print(f"synthetic GPT {path} {len(img)} B partition LBA {first}..{last}")
