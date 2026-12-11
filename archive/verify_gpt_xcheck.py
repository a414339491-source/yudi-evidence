#!/usr/bin/env python3
"""Primary/backup GPT cross-verification for the extracted yudi factory layout.

For each LUN (0-5) in the partition-layout dir:
  - primary header CRC + entries CRC
  - backup header CRC + entries CRC
  - entry-by-entry equality between primary and backup arrays
    (type GUID, unique GUID, first/last LBA, attributes, name)
Template specials (userdata placeholder, patch-rewritten header fields)
are reported separately, not counted as mismatches.
Read-only. Usage: verify_gpt_xcheck.py <partition-layout-dir> <out-report>
"""
import struct
import sys
import zlib
from pathlib import Path

SECTOR = 4096
ZERO_GUID = b"\x00" * 16


def parse_header(buf, off):
    sig, rev, hsize, crc, _r, my_lba, alt_lba, first_u, last_u = \
        struct.unpack_from("<8sIIIIQQQQ", buf, off)
    ent_lba, num_ent, ent_size, ent_crc = struct.unpack_from("<QIII", buf, off + 72)
    assert sig == b"EFI PART", f"bad signature at {off}"
    raw = bytearray(buf[off:off + hsize])
    struct.pack_into("<I", raw, 16, 0)
    hdr_crc_ok = (zlib.crc32(bytes(raw)) & 0xFFFFFFFF) == crc
    return {
        "hsize": hsize, "crc_stored": crc, "hdr_crc_ok": hdr_crc_ok,
        "my_lba": my_lba, "alt_lba": alt_lba, "first_usable": first_u,
        "last_usable": last_u, "ent_lba": ent_lba, "num_ent": num_ent,
        "ent_size": ent_size, "ent_crc": ent_crc,
    }


def parse_entries(buf, off, num, size):
    out = []
    for i in range(num):
        e = buf[off + i * size: off + (i + 1) * size]
        if len(e) < 56 or e[:16] == ZERO_GUID:
            continue
        first, last, attrs = struct.unpack_from("<QQQ", e, 32)
        name = e[56:128].decode("utf-16-le", "replace").rstrip("\x00")
        out.append({
            "idx": i, "type": e[0:16], "uniq": e[16:32],
            "first": first, "last": last, "attrs": attrs, "name": name,
            "raw": bytes(e),
        })
    return out


def main():
    lay = Path(sys.argv[1])
    lines = []
    for lun in range(6):
        main_f = lay / f"gpt_main{lun}.bin"
        back_f = lay / f"gpt_backup{lun}.bin"
        mb = main_f.read_bytes()
        bb = back_f.read_bytes()
        ph = parse_header(mb, SECTOR)  # header at LBA1
        p_off = ph["ent_lba"] * SECTOR
        p_blob = mb[p_off: p_off + ph["num_ent"] * ph["ent_size"]]
        p_crc_ok = (zlib.crc32(p_blob) & 0xFFFFFFFF) == ph["ent_crc"]
        prim = parse_entries(mb, p_off, ph["num_ent"], ph["ent_size"])

        bh_off = len(bb) - SECTOR  # backup header in the file's last block
        bh = parse_header(bb, bh_off)
        b_off = 0  # backup entry array sits at the start of the backup file
        b_blob = bb[b_off: b_off + bh["num_ent"] * bh["ent_size"]]
        b_crc_ok = (zlib.crc32(b_blob) & 0xFFFFFFFF) == bh["ent_crc"]
        back = parse_entries(bb, b_off, bh["num_ent"], bh["ent_size"])

        lines.append(f"== LUN{lun}")
        lines.append(f"   primary: hdr_crc_ok={ph['hdr_crc_ok']} entries_crc_ok={p_crc_ok} "
                     f"entries={len(prim)} last_usable={ph['last_usable']} alt_lba={ph['alt_lba']}")
        lines.append(f"   backup : hdr_crc_ok={bh['hdr_crc_ok']} entries_crc_ok={b_crc_ok} "
                     f"entries={len(back)} my_lba={bh['my_lba']} alt_lba={bh['alt_lba']}")

        pmap = {e["idx"]: e for e in prim}
        bmap = {e["idx"]: e for e in back}
        diffs, specials = [], []
        for idx in sorted(set(pmap) | set(bmap)):
            p, b = pmap.get(idx), bmap.get(idx)
            if p is None or b is None:
                diffs.append(f"idx {idx}: present in only one side")
                continue
            if p["raw"] == b["raw"]:
                continue
            fields = [f for f in ("type", "uniq", "first", "last", "attrs", "name")
                      if p[f] != b[f]]
            note = (f"idx {idx} '{p['name']}': fields differ {fields} "
                    f"(primary last={p['last']}, backup last={b['last']})")
            if p["name"] == "userdata":
                specials.append(note + " [template: userdata end is patch-rewritten at flash time]")
            else:
                diffs.append(note)
        lines.append(f"   entry equality: {'ALL EQUAL' if not diffs and not specials else 'see below'}")
        for d in diffs:
            lines.append(f"   DIFF: {d}")
        for s in specials:
            lines.append(f"   SPECIAL: {s}")
        # header cross-fields that patch rewrites are expected to be template values
        lines.append(f"   header cross-check: primary.my_lba={ph['my_lba']} vs backup.alt_lba={bh['alt_lba']}; "
                     f"primary.alt_lba={ph['alt_lba']} vs backup.my_lba={bh['my_lba']} "
                     f"(template values; backup position is patch-rewritten per real disk size)")
    report = "\n".join(lines) + "\n"
    Path(sys.argv[2]).write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
