import struct, zlib, os, re

D = "/mnt/d/yudi-flash-prep/stock-recovery/partition-layout"

def parse_gpt(path, sector):
    data = open(path, "rb").read()
    hoff = sector  # header at LBA1
    if data[hoff:hoff+8] != b"EFI PART":
        return None
    (sig, rev, hsize, hcrc, rsvd, cur_lba, alt_lba, first_usable, last_usable) = struct.unpack("<8sIIIIQQQQ", data[hoff:hoff+56])
    disk_guid = data[hoff+56:hoff+72]
    (entries_lba, num_entries, entry_size, entries_crc) = struct.unpack("<QIII", data[hoff+72:hoff+92])
    eoff = entries_lba * sector
    raw = data[eoff:eoff + num_entries * entry_size]
    crc_ok = (zlib.crc32(raw) & 0xFFFFFFFF) == entries_crc
    parts = []
    for i in range(num_entries):
        e = raw[i*entry_size:(i+1)*entry_size]
        if e[0:16] == b"\x00" * 16:
            continue
        first, last, attrs = struct.unpack("<QQQ", e[32:56])
        name = e[56:128].decode("utf-16-le", "replace").rstrip("\x00")
        parts.append((name, first, last, (last - first + 1) * sector))
    return dict(cur=cur_lba, alt=alt_lba, first_usable=first_usable, last_usable=last_usable,
                crc_ok=crc_ok, parts=parts, total_blocks=alt_lba + 1)

def rawprogram_info(n):
    p = os.path.join(D, f"rawprogram{n}.xml")
    if not os.path.exists(p):
        return None
    txt = open(p, encoding="utf-8", errors="replace").read()
    ss = re.search(r'SECTOR_SIZE_IN_BYTES="(\d+)"', txt)
    progs = re.findall(r'label="([^"]+)"', txt)
    return (int(ss.group(1)) if ss else None, progs)

lines = []
for lun in range(6):
    rp = rawprogram_info(lun)
    sector = rp[0] if rp and rp[0] else 4096
    g = parse_gpt(os.path.join(D, f"gpt_main{lun}.bin"), sector)
    lines.append(f"== LUN{lun} sector={sector} rawprogram_entries={len(rp[1]) if rp else '?'}")
    if g is None:
        lines.append("   GPT header NOT FOUND")
        continue
    cap = g["total_blocks"] * sector
    lines.append(f"   partitions={len(g['parts'])} entries_crc_ok={g['crc_ok']} total_blocks={g['total_blocks']} capacity={cap} bytes ({cap/2**30:.2f} GiB) last_usable={g['last_usable']}")
    for name, first, last, size in g["parts"]:
        lines.append(f"   - {name}: LBA {first}..{last} size={size} ({size/2**20:.1f} MiB)")
    # backup consistency: signature present near end of backup file
    b = open(os.path.join(D, f"gpt_backup{lun}.bin"), "rb").read()
    lines.append(f"   backup file: {len(b)} bytes, EFI PART present: {b'EFI PART' in b}")
out = "\n".join(lines)
print(out)
open(os.path.join(D, "parse-report.txt"), "w", encoding="utf-8").write(out + "\n")
