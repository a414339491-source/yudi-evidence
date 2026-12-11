#!/usr/bin/env python3
"""Independent checker for the synthetic loader-probe candidate image.

Verifies: protective MBR, GPT header CRCs (primary + backup), partition
entry CRC, ESP entry (type GUID, bounds, name); then extracts the ESP and
reads back every expected file with mtools and compares SHA-256 against
the build manifest. Prints one PASS/FAIL line per check; exit 1 on failure.

Usage: check_candidate.py <image> <manifest.json>
"""
import hashlib, json, os, struct, subprocess, sys, tempfile, zlib

SECTOR = 512
ESP_TYPE = bytes.fromhex("28732ac11ff8d211ba4b00a0c93ec93b")

fails = []
def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    if not ok:
        fails.append(name)

def main() -> None:
    img_path, manifest_path = sys.argv[1], sys.argv[2]
    man = json.load(open(manifest_path))
    img = open(img_path, "rb").read()
    total = len(img) // SECTOR
    check("image size matches manifest", len(img) == man["image_bytes"],
          f"{len(img)} B")
    check("image sha256 matches manifest",
          hashlib.sha256(img).hexdigest() == man["image_sha256"])
    check("protective MBR signature", img[510:512] == b"\x55\xaa")
    check("protective MBR type 0xEE", img[446 + 4] == 0xEE)
    hdr = img[SECTOR:SECTOR + 92]
    check("GPT signature", hdr[0:8] == b"EFI PART")
    check("GPT header size field", struct.unpack_from("<I", hdr, 12)[0] == 92)
    stored = struct.unpack_from("<I", hdr, 16)[0]
    hcopy = bytearray(hdr); struct.pack_into("<I", hcopy, 16, 0)
    check("GPT header CRC", (zlib.crc32(bytes(hcopy)) & 0xFFFFFFFF) == stored)
    entries_lba = struct.unpack_from("<Q", hdr, 72)[0]
    n_entries, entry_size = struct.unpack_from("<II", hdr, 80)
    entries = img[entries_lba * SECTOR: entries_lba * SECTOR + n_entries * entry_size]
    stored_ecrc = struct.unpack_from("<I", hdr, 88)[0]
    check("GPT entries CRC", (zlib.crc32(entries) & 0xFFFFFFFF) == stored_ecrc)
    e = entries[0:128]
    check("ESP type GUID", e[0:16] == ESP_TYPE)
    first, last = struct.unpack_from("<QQ", e, 32)
    check("ESP bounds match manifest",
          first == man["esp_first_lba"] and last - first + 1 == man["esp_sectors"],
          f"LBA {first}..{last}")
    name = e[56:128].decode("utf-16-le").rstrip("\x00")
    check("ESP partition name", name == "ESP", name)
    bhdr = img[(total - 1) * SECTOR:(total - 1) * SECTOR + 92]
    check("backup GPT signature", bhdr[0:8] == b"EFI PART")
    bcopy = bytearray(bhdr); stored_b = struct.unpack_from("<I", bhdr, 16)[0]
    struct.pack_into("<I", bcopy, 16, 0)
    check("backup GPT header CRC", (zlib.crc32(bytes(bcopy)) & 0xFFFFFFFF) == stored_b)
    esp = img[first * SECTOR:(last + 1) * SECTOR]
    check("ESP sha256 matches manifest",
          hashlib.sha256(esp).hexdigest() == man["esp_sha256"])
    # Read back every file through the FAT driver (mtools), not by offset.
    with tempfile.TemporaryDirectory() as td:
        espf = os.path.join(td, "esp.img")
        open(espf, "wb").write(esp)
        env = dict(os.environ)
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
