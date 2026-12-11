import hashlib
import json
import struct
import sys
from pathlib import Path

p = Path.home() / "workspace/yudi-prep/candidate-inputs/kernel-collection-26C5035r.macho"
data = p.read_bytes()
magic, cpu, subtype, kind, ncmds, cmdsize = struct.unpack_from("<6I", data, 0)
assert magic == 0xFEEDFACF, hex(magic)
print("cpu", hex(cpu), "subtype", hex(subtype), "ncmds", ncmds)
commands = []
segments = []
symtab = None
off = 32
for _ in range(ncmds):
    cmd, length = struct.unpack_from("<II", data, off)
    commands.append((cmd, off, length))
    if cmd == 0x19:  # LC_SEGMENT_64
        name = data[off + 8:off + 24].rstrip(b"\0").decode()
        vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<4Q", data, off + 24)
        segments.append(dict(name=name, va=vmaddr, size=vmsize, off=fileoff, fsize=filesize))
    if cmd == 2:  # LC_SYMTAB
        symtab = struct.unpack_from("<4I", data, off + 8)
    off += length
print("segments:", [(s["name"], hex(s["va"])) for s in segments])
symoff, count, stroff, strsize = symtab
strings = data[stroff:stroff + strsize]
exports = {}
for i in range(count):
    strx, k, _, _, address = struct.unpack_from("<IBBHQ", data, symoff + i * 16)
    if k & 0xE0 or not k & 1 or not k & 0x0E:
        continue
    end = strings.find(b"\0", strx)
    name = strings[strx:end].decode()
    exports.setdefault(address, []).append(name)
by_name = {}
for va, ns in exports.items():
    for n in ns:
        by_name[n] = va
iosd = {n: va for n, va in by_name.items() if "IOBlockStorageDevice" in n}
print("IOBlockStorageDevice exports:", len(iosd))
vt = by_name.get("__ZTV20IOBlockStorageDevice")
print("vtable VA:", hex(vt) if vt else None)


def backed(va, length):
    for s in segments:
        if s["va"] <= va and va + length <= s["va"] + s["fsize"]:
            at = s["off"] + (va - s["va"])
            return data[at:at + length]
    raise ValueError(f"unbacked {va:#x}")


slots = []
raw = backed(vt + 16, 322 * 8)
for i in range(322):
    (target,) = struct.unpack_from("<Q", raw, i * 8)
    slots.append(target & 0x0000FFFFFFFFFFFF if target >> 48 else target)
named = sum(1 for t in slots if t in exports)
print("slots with exported targets:", named, "/322")
out = dict(
    collection_sha256=hashlib.sha256(data).hexdigest(),
    collection_bytes=len(data),
    vtable_va=hex(vt),
    exports={n: hex(v) for n, v in sorted(iosd.items())},
    slot_targets=[hex(t) for t in slots],
)
Path("/tmp/iosd-bindings-source.json").write_text(json.dumps(out, indent=1))
print("saved /tmp/iosd-bindings-source.json")
