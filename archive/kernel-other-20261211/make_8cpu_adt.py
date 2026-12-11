#!/usr/bin/env python3
# QEMU-only EXPERIMENT: 8 CPUs with QEMU virt dumpdtb geometry (reg 0..7, psci hvc, GICv3 virt).
# Identity values never printed. Not yudi hardware values.
import sys,os,struct,hashlib,json
sys.path.insert(0,os.path.expanduser('archive/kernel-today-20261211/j-cpus'))
from adt_q1 import parse,ser,child,name,get,setp,pname,diff,SRC
raw=open(SRC,'rb').read(); root,end=parse(raw); assert end==len(raw) and ser(root)==raw
orig,_=parse(raw)
cpus=child(root,'cpus'); assert [name(c) for c in cpus.children]==[f'cpu{i}' for i in range(8)]
for i,c in enumerate(cpus.children):
    setp(c,'reg',struct.pack('<I',i))  # QEMU virt8.dtb reg 0..7
    # cluster-type/timebase/compatible/state kept as-is (single diagnostic; noted in report)
io=child(root,'arm-io'); intc=child(io,'intc')
setp(io,'ranges',struct.pack('<QQQ',0,0x08000000,0x01000000))
setp(intc,'reg',struct.pack('<QQQQ',0,0x10000,0x0A0000,0xF60000))
setp(intc,'redistributor-stride',struct.pack('<Q',0x20000))
setp(child(root,'psci'),'method',b'hvc\0')
ch=child(root,'chosen')
if get(ch,'kernel-ctrr-to-be-enabled') is None:
    nm=b'kernel-ctrr-to-be-enabled'; ch.props.append([nm+b'\0'*(32-len(nm)),struct.pack('<I',1),b''])
data=ser(root); out=os.path.expanduser('archive/kernel-other-20261211/kernel-8cpu-qemu-EXPERIMENT.adt')
open(out,'wb').write(data); back,e2=parse(data); assert e2==len(data) and ser(back)==data
print(f"EXPERIMENT 8cpu bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
cp=child(back,'cpus')
print("cpus",[(name(c),struct.unpack('<I',get(c,'reg')[1])[0],get(c,'state')[1],hex(struct.unpack('<I',get(c,'cluster-type')[1])[0]) if get(c,'cluster-type') else None,struct.unpack('<I',get(c,'timebase-frequency')[1])[0]) for c in cp.children])
print("psci",get(child(back,'psci'),'method')[1])
print("diff:"); [print(' ',x) for x in diff(orig,back)]
