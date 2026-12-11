#!/usr/bin/env python3
# Read-only Mach-O fileset / prelink-info parser for K2. No writes to input.
import struct, sys, plistlib, re, json, collections
P='[REDACTED_PATH]'
d=open(P,'rb').read()
def cstr(o):
    e=d.find(b'\0',o); return d[o:e].decode('utf-8','replace')
def header(off):
    magic,cput,sub,ft,ncmds,sizeof,flags,res=struct.unpack_from('<IIIIIIII',d,off)
    return dict(magic=magic,cput=cput,sub=sub,filetype=ft,ncmds=ncmds,sizeofcmds=sizeof,flags=flags)
def cmds(off):
    h=header(off); o=off+32; out=[]
    for i in range(h['ncmds']):
        cmd,sz=struct.unpack_from('<II',d,o); out.append((cmd,sz,o)); o+=sz
    return h,out
def segments(off):
    h,cs=cmds(off); segs=[]
    for cmd,sz,o in cs:
        if cmd==0x19: # LC_SEGMENT_64
            name=d[o+8:o+24].split(b'\0')[0].decode()
            vmaddr,vmsize,fileoff,filesize,maxp,initp,nsects,flags=struct.unpack_from('<QQQQIIII',d,o+24)
            sects=[]
            so=o+72
            for j in range(nsects):
                sn=d[so:so+16].split(b'\0')[0].decode(); sg=d[so+16:so+32].split(b'\0')[0].decode()
                addr,size=struct.unpack_from('<QQ',d,so+32); offset,=struct.unpack_from('<I',d,so+48)
                sects.append((sg,sn,addr,size,offset)); so+=80
            segs.append(dict(name=name,vmaddr=vmaddr,vmsize=vmsize,fileoff=fileoff,filesize=filesize,sects=sects))
    return segs
if __name__=='__main__':
    h,cs=cmds(0)
    print('HEADER',h)
    print('CMD_COUNTS',collections.Counter(hex(c) for c,s,o in cs))
    entries=[]
    for cmd,sz,o in cs:
        if cmd==0x80000035: # LC_FILESET_ENTRY
            vmaddr,fileoff=struct.unpack_from('<QQ',d,o+8); stroff,=struct.unpack_from('<I',d,o+24)
            entries.append((cstr(o+stroff),vmaddr,fileoff))
        elif cmd in (0x2,0xb,0x80000022,0x1d,0x26,0x80000028,0x32,0x80000034,0x80000036):
            print('LC',hex(cmd),'size',sz,'raw',d[o:o+min(sz,64)].hex())
    print(f'FILESET_ENTRIES {len(entries)}')
    for n,v,f in entries: print(f'ENTRY {n} vmaddr={v:#x} fileoff={f}')
    print('SEGMENTS_TOP')
    for s in segments(0):
        print(f"SEG {s['name']} vm={s['vmaddr']:#x} vmsize={s['vmsize']} fileoff={s['fileoff']} filesize={s['filesize']}")
        for sg,sn,a,sz,off in s['sects']: print(f'  SECT {sg},{sn} addr={a:#x} size={sz} off={off}')
