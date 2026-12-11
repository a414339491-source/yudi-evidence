import hashlib
import json
import struct
from pathlib import Path

p = Path.home() / "workspace/yudi-prep/candidate-inputs/kernel-collection-26C5035r.macho"
data = p.read_bytes()
ncmds = struct.unpack_from("<I", data, 16)[0]
off = 32
entries, top_segs = [], []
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
        all_symbols.setdefault(address, []).append(strings[strx:end].decode())

BASE = 0xFFFFFFF007004000
VT = 0xFFFFFFF00891CB70
raw = backed(VT + 16, 322 * 8)
slot_names, slot_vas = [], []
for i in range(322):
    (word,) = struct.unpack_from("<Q", raw, i * 8)
    target = BASE + (word & 0x3FFFFFFF)
    slot_vas.append(target)
    names = all_symbols.get(target, [])
    slot_names.append(names[0] if names else None)
assert all(slot_names), "unresolved slot names remain"
reference = json.loads(Path("/tmp/reference-names.json").read_text())
assert len(reference) == 322
mismatch = [(i, reference[i], slot_names[i]) for i in range(322) if reference[i] != slot_names[i]]
print("slot name mismatches vs reference compile:", len(mismatch))
for m in mismatch[:10]:
    print(m)
exports = {}
for va, names in all_symbols.items():
    for n in names:
        if "IOBlockStorageDevice" in n:
            exports[n] = va
print("IOBlockStorageDevice exports:", len(exports))
out = dict(
    original_candidate_sha256=hashlib.sha256(data).hexdigest(),
    original_candidate_bytes=len(data),
    vtable_va=hex(VT),
    slot_count=322,
    slots=[dict(name=slot_names[i], va=hex(slot_vas[i])) for i in range(322)],
    exports={k: hex(v) for k, v in sorted(exports.items())},
    slot_names_match_reference=len(mismatch) == 0,
)
Path("/tmp/yudi-storage-bindings-source.json").write_text(json.dumps(out, indent=1))
print("saved /tmp/yudi-storage-bindings-source.json")
