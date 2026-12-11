#!/usr/bin/env python3
"""Static evidence for board-sim-v2: parse the candidate DTS memory node and the
v2 config mechanically and compare. No assertions without a parsed source."""
import re, sys

dts = open(sys.argv[1]).read()
m = re.search(r'memory@([0-9a-fA-F]+)\s*\{\s*device_type = "memory";\s*reg = <0x([0-9a-fA-F]+) 0x([0-9a-fA-F]+) 0x([0-9a-fA-F]+) 0x([0-9a-fA-F]+)>', dts)
assert m, 'memory node not found'
node_addr = int(m.group(1), 16)
base = (int(m.group(2), 16) << 32) | int(m.group(3), 16)
size = (int(m.group(4), 16) << 32) | int(m.group(5), 16)
print(f'DTS memory node: @{node_addr:#x} base={base:#x} size={size:#x} ({size / 2**30:.0f} GiB), end={base + size:#x}')
assert node_addr == base

cfg = open(sys.argv[2]).read()
cbase = int(re.search(r'owned_memory_base = (0x[0-9a-fA-F]+)', cfg).group(1), 16)
csize = int(re.search(r'owned_memory_size = (0x[0-9a-fA-F]+)', cfg).group(1), 16)
print(f'v2 config:      base={cbase:#x} size={csize:#x} ({csize / 2**30:.0f} GiB), end={cbase + csize:#x}')
assert (cbase, csize) == (base, size), 'v2 window != DTS single exposed range'
print('MATCH: v2 window == DTS single exposed range (exact)')

old = 0x1_0000_0000
print(f'old 4 GiB value: end would be {base + old:#x}, exceeds DTS end by {(base + old) - (base + size):#x} (1 GiB)')
args = re.search(r'args = \[(.*?)\]', cfg).group(1)
assert 'native-ufs-root' not in args and 'data-persist' not in args
print(f'args clean (no native-ufs-root / data-persist): {args}')
print('V2 STATIC EVIDENCE: PASS')
