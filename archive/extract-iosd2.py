import hashlib
import json
import struct
from pathlib import Path

p = Path.home() / "workspace/yudi-prep/candidate-inputs/kernel-collection-26C5035r.macho"
data = p.read_bytes()
ncmds = struct.unpack_from("<I", data, 16)[0]
off = 32
entries = []
for _ in range(ncmds):
    cmd, length = struct.unpack_from("<II", data, off)
    if cmd == 0x80000035:  # LC_FILESET_ENTRY
        vmaddr, fileoff = struct.unpack_from("<2Q", data, off + 8)
        idoff = struct.unpack_from("<I", data, off + 24)[0]
        end = data.index(b"\0", off + idoff)
        entries.append((data[off + idoff:end].decode(), vmaddr, fileoff))
    off += length
print("fileset entries:", len(entries))
target = [e for e in entries if "IOStorageFamily" in e[0]]
print("IOStorageFamily entries:", target)


def parse_nested(fileoff):
    magic, cpu, subtype, kind, n, _ = struct.unpack_from("<6I", data, fileoff)
    assert magic == 0xFEEDFACF, hex(magic)
    o = fileoff + 32
    segs, symtab = [], None
    for _ in range(n):
        c, l = struct.unpack_from("<II", data, o)
        if c == 0x19:
            nm = data[o + 8:o + 24].rstrip(b"\0").decode()
            va, vs, fo, fs = struct.unpack_from("<4Q", data, o + 24)
            segs.append((nm, va, fo, fs))
        elif c == 2:
            symtab = struct.unpack_from("<4I", data, o + 8)
        o += l
    return segs, symtab


for name, vmaddr, fileoff in target:
    segs, symtab = parse_nested(fileoff)
    print(name, "segments:", [(s[0], hex(s[1])) for s in segs], "symtab:", bool(symtab))
    if not symtab:
        continue
    symoff, count, stroff, strsize = symtab
    strings = data[stroff:stroff + strsize]
    by_name = {}
    for i in range(count):
        strx, k, _, _, address = struct.unpack_from("<IBBHQ", data, symoff + i * 16)
        if strx >= strsize:
            continue
        end = strings.find(b"\0", strx)
        nm = strings[strx:end].decode()
        if "IOBlockStorageDevice" in nm:
            by_name[nm] = address
    print("IOBlockStorageDevice symbols in nested image:", len(by_name))
    vt = by_name.get("__ZTV20IOBlockStorageDevice")
    print("vtable VA:", hex(vt) if vt else None)
    if vt:
        def backed(va, length):
            for nm2, va2, fo2, fs2 in segs:
                if va2 <= va and va + length <= va2 + fs2:
                    at = fo2 + (va - va2)
                    return data[at:at + length]
            raise ValueError(hex(va))
        raw = backed(vt + 16, 322 * 8)
        slots = [struct.unpack_from("<Q", raw, i * 8)[0] for i in range(322)]
        addr2name = {v: k for k, v in by_name.items()}
        named = sum(1 for t in slots if t in addr2name)
        print("slots resolving to named IOBlockStorageDevice symbols:", named, "/322")
        out = dict(collection_sha256=hashlib.sha256(data).hexdigest(),
                   vtable_va=hex(vt),
                   exports={k: hex(v) for k, v in sorted(by_name.items())},
                   slot_targets=[hex(t) for t in slots])
        Path("/tmp/iosd-bindings-source.json").write_text(json.dumps(out, indent=1))
        print("saved /tmp/iosd-bindings-source.json")
