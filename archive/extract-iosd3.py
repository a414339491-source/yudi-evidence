import json
import struct
from pathlib import Path

p = Path.home() / "workspace/yudi-prep/candidate-inputs/kernel-collection-26C5035r.macho"
data = p.read_bytes()
ncmds = struct.unpack_from("<I", data, 16)[0]
off = 32
entries = []
top_segs = []
for _ in range(ncmds):
    cmd, length = struct.unpack_from("<II", data, off)
    if cmd == 0x80000035:
        vmaddr, fileoff = struct.unpack_from("<2Q", data, off + 8)
        idoff = struct.unpack_from("<I", data, off + 24)[0]
        end = data.index(b"\0", off + idoff)
        entries.append((data[off + idoff:end].decode(), vmaddr, fileoff))
    if cmd == 0x19:
        nm = data[off + 8:off + 24].rstrip(b"\0").decode()
        va, vs, fo, fs = struct.unpack_from("<4Q", data, off + 24)
        top_segs.append((nm, va, fo, fs))
    off += length


def backed(va, length):
    for nm, va2, fo2, fs2 in top_segs:
        if va2 <= va and va + length <= va2 + fs2:
            at = fo2 + (va - va2)
            return data[at:at + length]
    raise ValueError(hex(va))


all_symbols = {}
for name, vmaddr, fileoff in entries:
    magic, cpu, subtype, kind, n, _ = struct.unpack_from("<6I", data, fileoff)
    if magic != 0xFEEDFACF:
        continue
    o = fileoff + 32
    symtab = None
    for _ in range(n):
        c, l = struct.unpack_from("<II", data, o)
        if c == 2:
            symtab = struct.unpack_from("<4I", data, o + 8)
        o += l
    if not symtab:
        continue
    symoff, count, stroff, strsize = symtab
    strings = data[stroff:stroff + strsize]
    for i in range(count):
        strx, k, _, _, address = struct.unpack_from("<IBBHQ", data, symoff + i * 16)
        if strx >= strsize or address == 0:
            continue
        end = strings.find(b"\0", strx)
        nm = strings[strx:end].decode()
        all_symbols.setdefault(address, []).append(nm)
print("total symbols:", len(all_symbols))

vt = 0xFFFFFFFFFF00891CB70 & 0x0000FFFFFFFFFFFF
vt = 0xFFFFFFF00891CB70
raw = backed(vt + 16, 322 * 8)
slots = [struct.unpack_from("<Q", raw, i * 8)[0] for i in range(322)]
base = 0xFFFFFFF007004000
for label, fn in [
    ("low36+base", lambda r: base + (r & ((1 << 36) - 1))),
    ("low43+base", lambda r: base + (r & ((1 << 43) - 1))),
    ("low36 abs", lambda r: r & ((1 << 36) - 1)),
    ("low51", lambda r: r & ((1 << 51) - 1)),
]:
    hits = sum(1 for s in slots if fn(s) in all_symbols)
    print(label, "hits:", hits, "/322")
