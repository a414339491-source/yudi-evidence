import struct, sys

# Dump the chained-fixups import symbol names of a linked Mach-O image.
path = sys.argv[1]
data = open(path, "rb").read()
magic, = struct.unpack_from("<I", data, 0)
assert magic == 0xFEEDFACF
ncmds, = struct.unpack_from("<I", data, 16)
off = 32
fix = None
for i in range(ncmds):
    cmd, cmdsize = struct.unpack_from("<II", data, off)
    if cmd == 0x80000034:  # LC_DYLD_CHAINED_FIXUPS
        fix = struct.unpack_from("<II", data, off + 8)
    off += cmdsize
assert fix, "no chained fixups"
dataoff, _ = fix
ver, starts_off, imports_off, symbols_off, imports_count, imports_fmt, symbols_fmt = struct.unpack_from("<7I", data, dataoff)
print(f"imports_count={imports_count} imports_format={imports_fmt} symbols_format={symbols_fmt}")
pool = dataoff + symbols_off
names = []
for i in range(imports_count):
    if imports_fmt == 1:
        (entry,) = struct.unpack_from("<I", data, dataoff + imports_off + 4 * i)
        name_off = entry >> 9  # lib:8, weak:1, then name offset bits
        # dyld_chained_fixups_import (fmt 1): uint32 { lib:8, weak_import:1, reserved:7, name_offset:16 }? name is at bits 16.. in some ABIs; try both decodings below
        name_off_alt = entry >> 16
        def readname(o):
            end = data.index(b"\0", pool + o)
            return data[pool + o:end].decode(errors="replace")
        nm1, nm2 = readname(name_off), readname(name_off_alt)
        names.append((i, hex(entry), nm1, nm2))
    else:
        (entry,) = struct.unpack_from("<Q", data, dataoff + imports_off + 8 * i)
        name_off = entry >> 24
        end = data.index(b"\0", pool + name_off)
        names.append((i, hex(entry), data[pool + name_off:end].decode(errors="replace"), ""))
for n in names:
    print(n)
