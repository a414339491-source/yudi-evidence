#!/usr/bin/env python3
"""Independent checker for the desktop-first full image.

Implementation path independent of the builder: parses GPT from both the
new image and the delivered baseline, compares partition tables, verifies
CRCs, extracts the ESP and reads back every manifest file via mtools, and
hashes the OS/SystemOS partition regions of both images for byte equality.
Usage: check_full.py <new_image> <esp_manifest.json> <baseline_image>
"""
import hashlib, json, os, struct, subprocess, sys, tempfile, zlib

SECTOR = 512
fails = []
def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    if not ok:
        fails.append(name)

def sha256_region(path, start, length):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(start)
        left = length
        while left:
            chunk = f.read(min(8 * 1024 * 1024, left))
            if not chunk:
                break
            h.update(chunk)
            left -= len(chunk)
    return h.hexdigest()

def parse_gpt(path):
    with open(path, "rb") as f:
        data = f.read(34 * SECTOR)
    hdr = data[SECTOR:SECTOR + 92]
    elba, n, esz = struct.unpack_from("<QII", hdr, 72)
    ents = data[elba * SECTOR: elba * SECTOR + n * esz]
    parts = []
    for i in range(n):
        e = ents[i * esz:(i + 1) * esz]
        if e[0:16] == b"\x00" * 16:
            continue
        first, last = struct.unpack_from("<QQ", e, 32)
        parts.append((e[0:16], e[16:32], first, last,
                      e[56:128].decode("utf-16-le", "ignore").rstrip("\x00")))
    return hdr, ents, parts

def main():
    img_path, manifest_path, base_path = sys.argv[1], sys.argv[2], sys.argv[3]
    man = json.load(open(manifest_path))
    total = os.path.getsize(img_path) // SECTOR
    with open(img_path, "rb") as f:
        head = f.read(34 * SECTOR)
        f.seek((total - 33) * SECTOR)
        tail = f.read(33 * SECTOR)
    check("protective MBR signature", head[510:512] == b"\x55\xaa")
    check("protective MBR type 0xEE", head[446 + 4] == 0xEE)
    hdr, ents, parts = parse_gpt(img_path)
    check("GPT signature", hdr[0:8] == b"EFI PART")
    stored = struct.unpack_from("<I", hdr, 16)[0]
    hcopy = bytearray(hdr); struct.pack_into("<I", hcopy, 16, 0)
    check("GPT header CRC", (zlib.crc32(bytes(hcopy)) & 0xFFFFFFFF) == stored)
    stored_ecrc = struct.unpack_from("<I", hdr, 88)[0]
    check("GPT entries CRC", (zlib.crc32(ents) & 0xFFFFFFFF) == stored_ecrc)
    bhdr = tail[32 * SECTOR:32 * SECTOR + 92]
    check("backup GPT signature", bhdr[0:8] == b"EFI PART")
    bcopy = bytearray(bhdr); stored_b = struct.unpack_from("<I", bhdr, 16)[0]
    struct.pack_into("<I", bcopy, 16, 0)
    check("backup GPT header CRC", (zlib.crc32(bytes(bcopy)) & 0xFFFFFFFF) == stored_b)
    _bh, bents, bparts = parse_gpt(base_path)
    check("partition table identical to delivered baseline",
          [p[:4] for p in parts] == [p[:4] for p in bparts],
          f"{len(parts)} partitions")
    esp_first, esp_last = parts[0][2], parts[0][3]
    check("ESP bounds", esp_first == 2048 and esp_last - esp_first + 1 == man["esp_sectors"],
          f"LBA {esp_first}..{esp_last}")
    esp = sha256_region(img_path, esp_first * SECTOR, man["esp_bytes"])
    check("ESP sha256 matches build manifest", esp == man["esp_sha256"], esp[:16])
    # Volume partitions byte-identical to baseline.
    for idx in (1, 2):
        _t, _u, first, last, name = parts[idx]
        nbytes = (last - first + 1) * SECTOR
        a = sha256_region(img_path, first * SECTOR, nbytes)
        b = sha256_region(base_path, first * SECTOR, nbytes)
        check(f"partition {name} byte-identical to baseline", a == b, a[:16])
    # ESP readback via mtools.
    with tempfile.TemporaryDirectory() as td:
        espf = os.path.join(td, "esp.img")
        with open(img_path, "rb") as f, open(espf, "wb") as out:
            f.seek(esp_first * SECTOR)
            left = man["esp_bytes"]
            while left:
                chunk = f.read(min(8 * 1024 * 1024, left))
                out.write(chunk)
                left -= len(chunk)
        env = dict(os.environ)
        env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
        for rel, want in sorted(man["files"].items()):
            dst = os.path.join(td, "out.bin")
            if os.path.exists(dst):
                os.unlink(dst)
            r = subprocess.run(["mcopy", "-i", espf, "-o", "::/" + rel, dst],
                               capture_output=True, env=env)
            if r.returncode != 0:
                check(f"readback {rel}", False, r.stderr.decode()[:80])
                continue
            got = hashlib.sha256(open(dst, "rb").read()).hexdigest()
            check(f"readback {rel}", got == want, got[:12])
    print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} FAILURE(S): {fails}")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
