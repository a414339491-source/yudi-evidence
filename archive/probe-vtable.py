import json
import struct
import sys
from pathlib import Path

tree = Path.home() / "rebuild-rental/temp/yudi-kernel/out/yudi/macos-27.3-26C5035r/yudi_macos_probe/tree"
sys.path.insert(0, str(tree / "kits/XnuPrelink"))
import native_prelink as np

obj = (tree / "build/storage-abi/IOBlockStorageDevice-reference.o").read_bytes()
om = np.macho(obj)
sycmd = next(at for command, at, size in om["commands"] if command == 2)
symoff, count, stroff, _ = struct.unpack_from("<4I", obj, sycmd + 8)
symbols = []
for i in range(count):
    ix, kind, _, _, value = struct.unpack_from("<IBBHQ", obj, symoff + i * 16)
    symbols.append(dict(name=obj[stroff + ix:obj.index(b"\0", stroff + ix)].decode(), value=value, kind=kind))
vtable = next(s["value"] for s in symbols if s["name"] == "__ZTV20IOBlockStorageDevice")
end = min(s["value"] for s in symbols if not s["kind"] & 0xE0 and s["kind"] & 0xE == 0xE and s["value"] > vtable)
relocations = {}
for segment in om["segments"]:
    for section in segment["sections"]:
        if section["va"] <= vtable < section["va"] + section["size"]:
            ro, rc = struct.unpack_from("<II", obj, section["command_offset"] + 56)
            for i in range(rc):
                address, word = struct.unpack_from("<II", obj, ro + i * 8)
                if word >> 27 & 1 and word >> 28 == 0 and word >> 25 & 3 == 3:
                    relocations[section["va"] + address] = symbols[word & 0xFFFFFF]["name"]
methods = []
for at in range(vtable + 16, end, 8):
    if at not in relocations:
        break
    methods.append(relocations[at])
print("methods:", len(methods), "pure:", methods.count("___cxa_pure_virtual"))
print("first3:", methods[:3])
print("last3:", methods[-3:])
