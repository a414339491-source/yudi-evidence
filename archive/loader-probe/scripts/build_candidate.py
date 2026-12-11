#!/usr/bin/env python3
"""Deterministic builder for the yudi synthetic loader-probe candidate.

Builds a GPT disk image whose single ESP partition carries the new layout
(manager trio + synthetic payloads) from a staging tree. Same inputs ->
same bytes: FAT volume serial pinned, all staging mtimes pinned to the FAT
epoch via SOURCE_DATE_EPOCH, GPT GUIDs derived from a fixed label string.

Usage: build_candidate.py <stage_dir> <out.img> <manifest.json>
Runs on the rental (needs mtools on PATH).
"""
import hashlib, json, os, struct, subprocess, sys, zlib

SECTOR = 512
ESP_SECTORS = 131072            # 64 MiB, same ESP size as the morning probe
HEAD_SECTORS = 2048             # 1 MiB before the ESP
TAIL_SECTORS = 2048             # 1 MiB for backup GPT
ESP_TYPE = bytes.fromhex("28732ac11ff8d211ba4b00a0c93ec93b")  # EFI System, LE GUID bytes


def guid_bytes(label: str) -> bytes:
    """Deterministic GUID: first 16 bytes of sha256(label), GUID field order."""
    h = hashlib.sha256(label.encode()).digest()
    d1, d2, d3 = struct.unpack_from("<IHH", h, 0)
    return struct.pack("<IHH", d1, d2, d3) + h[8:16]


def build_esp(stage: str, esp_path: str) -> None:
    env = dict(os.environ)
    env["SOURCE_DATE_EPOCH"] = "315532800"   # 1980-01-01T00:00:00Z
    if os.path.exists(esp_path):
        os.unlink(esp_path)
    with open(esp_path, "wb") as f:
        f.truncate(ESP_SECTORS * SECTOR)
    subprocess.run(
        ["mformat", "-i", esp_path, "-T", str(ESP_SECTORS), "-h", "64",
         "-s", "32", "-c", "4", "-v", "ESP", "-N", "19800101", "::"],
        check=True, env=env)
    # Fixed copy order: walk the staging tree deterministically.
    dirs, files = [], []
    for root, dnames, fnames in os.walk(stage):
        dnames.sort(); fnames.sort()
        rel = os.path.relpath(root, stage)
        for d in dnames:
            dirs.append(os.path.join(rel, d) if rel != "." else d)
        for fn in fnames:
            files.append(os.path.join(rel, fn) if rel != "." else fn)
    for d in sorted(dirs, key=lambda p: (p.count("/"), p)):
        target = "::/" + d.replace(os.sep, "/")
        subprocess.run(["mmd", "-i", esp_path, target], check=True, env=env)
    for rel in files:
        src = os.path.join(stage, rel)
        os.utime(src, (315532800, 315532800))
        target = "::/" + rel.replace(os.sep, "/")
        subprocess.run(["mcopy", "-i", esp_path, "-m", "-o", src, target],
                       check=True, env=env)


def wrap_gpt(esp: bytes, label: str) -> bytes:
    total = HEAD_SECTORS + ESP_SECTORS + TAIL_SECTORS
    disk = bytearray(total * SECTOR)
    disk_guid = guid_bytes(label + ":disk")
    part_guid = guid_bytes(label + ":esp")
    # Protective MBR
    disk[446 + 0:446 + 16] = bytes([0, 0, 2, 0, 0xEE, 0xFF, 0xFF, 0xFF]) + \
        struct.pack("<II", 1, min(total - 1, 0xFFFFFFFF))
    disk[510:512] = b"\x55\xaa"
    # Partition entries (128 x 128 B at LBA 2)
    entries = bytearray(128 * 128)
    name = "ESP".encode("utf-16-le")
    entries[0:16] = ESP_TYPE
    entries[16:32] = part_guid
    struct.pack_into("<QQQ", entries, 32, HEAD_SECTORS,
                     HEAD_SECTORS + ESP_SECTORS - 1, 0)
    entries[56:56 + len(name)] = name
    entries_crc = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
    def header(lba, backup_lba, entries_lba):
        h = bytearray(92)
        h[0:8] = b"EFI PART"
        struct.pack_into("<II", h, 8, 0x00010000, 92)
        struct.pack_into("<Q", h, 24, lba)
        struct.pack_into("<Q", h, 32, backup_lba)
        struct.pack_into("<Q", h, 40, 34)
        struct.pack_into("<Q", h, 48, total - 34)
        h[56:72] = disk_guid
        struct.pack_into("<Q", h, 72, entries_lba)
        struct.pack_into("<II", h, 80, 128, 128)
        struct.pack_into("<I", h, 88, entries_crc)
        crc = zlib.crc32(bytes(h)) & 0xFFFFFFFF
        struct.pack_into("<I", h, 16, crc)
        return h
    disk[SECTOR:SECTOR + 92] = header(1, total - 1, 2)
    disk[2 * SECTOR:2 * SECTOR + len(entries)] = entries
    # ESP contents
    start = HEAD_SECTORS * SECTOR
    disk[start:start + len(esp)] = esp
    # Backup: entries then header at the end
    bstart = (total - 33) * SECTOR
    disk[bstart:bstart + len(entries)] = entries
    disk[(total - 1) * SECTOR:(total - 1) * SECTOR + 92] = header(total - 1, 1, total - 33)
    return bytes(disk)


def main() -> None:
    stage, out_img, manifest_path = sys.argv[1], sys.argv[2], sys.argv[3]
    work = out_img + ".esp"
    build_esp(stage, work)
    esp = open(work, "rb").read()
    img = wrap_gpt(esp, "yudi-loader-synth-candidate")
    with open(out_img, "wb") as f:
        f.write(img)
    files = {}
    for root, _dn, fnames in os.walk(stage):
        for fn in fnames:
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, stage).replace(os.sep, "/")
            files[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    manifest = {
        "image": os.path.basename(out_img),
        "image_bytes": len(img),
        "image_sha256": hashlib.sha256(img).hexdigest(),
        "esp_bytes": len(esp),
        "esp_sha256": hashlib.sha256(esp).hexdigest(),
        "esp_first_lba": HEAD_SECTORS,
        "esp_sectors": ESP_SECTORS,
        "files": files,
    }
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    os.unlink(work)
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
