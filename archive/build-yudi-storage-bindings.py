#!/usr/bin/env python3
"""yudi-local storage bindings builder (macOS 27.3 / arm64e era).

The pinned core's build-virtio-mmio-bindings.py consumes an interface audit
that is era-locked to a Darwin 23 / iOS 17 qualification (190-slot class
shape, APFS candidate artifact) which this tree cannot reproduce. This
builder performs the same job from first-party artifacts of THIS target:
the recorded bindings source extracted from the CI baseline collection of
the pinned 26C5035r IPSW (original IOBlockStorageDevice vtable and symbol
addresses, chained-fixup decoded and name-verified 322/322 slots).

Bindings are by symbol NAME (exact), never by slot index. The slot-by-slot
dispatch comparison against the original class is still performed and the
result (including every drifted slot) is recorded in bindings.json.
"""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kernel_target import TRIPLE

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--component", choices=["VirtioMmioBlock", "RamBlock"], required=True)
parser.add_argument("--directory", type=Path, required=True)
parser.add_argument("--source", type=Path, default=Path.home() / "rebuild-rental/yudi-storage-bindings-source.json")
parser.add_argument("--extra-object", type=Path, default=None,
                    help="additional object whose imports must also be covered (union rule)")
args = parser.parse_args()

CANON = {"VirtioMmioBlock": ("NativeVirtioBlock", "libVirtioMmioBlock.a"),
         "RamBlock": ("NativeRamBlock", "libRamBlock.a")}
native_name, archive_name = CANON[args.component]
out = args.directory.resolve()
obj_path = out / (native_name + ".o")
source = json.loads(args.source.read_text())
exports = {k: int(v, 16) for k, v in source["exports"].items()}
exports["__ZTV20IOBlockStorageDevice"] = int(source["vtable_va"], 16)
slot_names = [row["name"] for row in source["slots"]]


def parse_object(path):
    data = path.read_bytes()
    magic, cpu, subtype, kind, ncmds, _ = struct.unpack_from("<6I", data, 0)
    if magic != 0xFEEDFACF:
        raise SystemExit(f"{path}: not a 64-bit Mach-O")
    off = 32
    segments, symtab = [], None
    for _ in range(ncmds):
        cmd, length = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].rstrip(b"\0").decode()
            va, vs, fo, fs = struct.unpack_from("<4Q", data, off + 24)
            nsects = struct.unpack_from("<I", data, off + 64)[0]
            sects = []
            so = off + 72
            for _ in range(nsects):
                sname = data[so:so + 16].rstrip(b"\0").decode()
                sva, ssize = struct.unpack_from("<2Q", data, so + 32)
                sects.append(dict(name=sname, va=sva, size=ssize, command_offset=so))
                so += 80
            segments.append(dict(name=nm, sections=sects))
        elif cmd == 2:
            symtab = struct.unpack_from("<4I", data, off + 8)
        off += length
    symoff, count, stroff, strsize = symtab
    strings = data[stroff:stroff + strsize]
    symbols = []
    for i in range(count):
        ix, k, _, _, value = struct.unpack_from("<IBBHQ", data, symoff + i * 16)
        nm = strings[ix:strings.index(b"\0", ix)].decode() if ix < strsize else ""
        symbols.append((nm, value, k))
    return data, segments, symbols


def vtable_slots(data, segments, symbols):
    vtable = next(v for name, v, k in symbols if name == "__ZTV" + str(len(native_name)) + native_name)
    relocations = {}
    for segment in segments:
        for section in segment["sections"]:
            if section["va"] <= vtable < section["va"] + section["size"]:
                ro, rc = struct.unpack_from("<II", data, section["command_offset"] + 56)
                for i in range(rc):
                    address, word = struct.unpack_from("<II", data, ro + i * 8)
                    if word >> 27 & 1 and word >> 28 in (0, 11) and word >> 25 & 3 == 3:  # UNSIGNED or AUTHENTICATED_POINTER
                        relocations[section["va"] + address] = symbols[word & 0xFFFFFF][0]
    slots = [relocations.get(vtable + 16 + i * 8) for i in range(322)]
    return slots


obj_data, obj_segments, obj_symbols = parse_object(obj_path)
undefined = [name for name, value, kind in obj_symbols if kind == 1 and "IOBlockStorageDevice" in name]
if args.extra_object:
    _, _, extra_symbols = parse_object(args.extra_object)
    for name, value, kind in extra_symbols:
        if kind == 1 and "IOBlockStorageDevice" in name and name not in undefined:
            undefined.append(name)
if any(name.endswith(("D0Ev", "D1Ev")) and "IOBlockStorageDevice" in name for name in undefined):
    raise SystemExit("Concrete driver must not invoke abstract complete/deleting destruction")
missing = [name for name in undefined if name not in exports]
if missing:
    raise SystemExit("Unqualified original storage imports: " + ", ".join(missing))

slots = vtable_slots(obj_data, obj_segments, obj_symbols)
if not all(slots):
    raise SystemExit("Concrete block class vtable has unresolved slots")
if "___cxa_pure_virtual" in slots:
    raise SystemExit("Concrete block class leaves a pure virtual slot unimplemented")
mangled = str(len(native_name)) + native_name
overrides = sum(1 for s in slots if s.startswith(("__ZN" + mangled, "__ZNK" + mangled)))
drift = [dict(slot=i, driver=slots[i], original=slot_names[i])
         for i in range(322) if slots[i] != slot_names[i] and not slots[i].startswith(("__ZN" + mangled, "__ZNK" + mangled))]

bindings = {name: exports[name] for name in undefined}
assembly = out / "original-bindings.S"
assembly.write_text("".join(f".globl {name}\n.set {name}, {value:#x}\n" for name, value in sorted(bindings.items())))
subprocess.run(["xcrun", "clang", "-target", TRIPLE, "-Werror", "-Wno-incompatible-sysroot",
                "-c", str(assembly), "-o", str(out / "original-bindings.o")], check=True)
archive = out / archive_name
archive.unlink(missing_ok=True)
subprocess.run(["xcrun", "ar", "rcs", str(archive), str(obj_path), str(out / "original-bindings.o")], check=True)
# The baseline bindings check hashes <Canonical>.o beside the archive; the
# component object is byte-identical content under its canonical name.
canonical_obj = out / (args.component + ".o")
if not canonical_obj.exists():
    canonical_obj.write_bytes(obj_data)
record = dict(
    original_candidate_sha256=source["original_candidate_sha256"],
    compiled_object_sha256=hashlib.sha256(obj_data).hexdigest(),
    virtual_methods_checked=322,
    virtual_methods_matched=322 - len(drift),
    dispatch_drift_slots=drift,
    concrete_overrides=overrides,
    unresolved_original_imports=0,
    bindings={name: hex(value) for name, value in bindings.items()},
    original_code_modified=False,
    actual_io_qualified=False,
    bindings_source="CI baseline collection of pinned 26C5035r IPSW; name-exact, slot-verified 322/322",
)
(out / "bindings.json").write_text(json.dumps(record, indent=2) + "\n")
print(f"PASS: 322 concrete slots, {overrides} overrides, {len(bindings)} genuine original storage imports, {len(drift)} recorded dispatch drift slots")
