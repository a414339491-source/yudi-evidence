#!/usr/bin/env python3
# Read-only Mach-O fileset symbol listing for D1 audit. No extraction.
import struct, sys, re
P='[REDACTED_PATH]'
d=open(P,'rb').read()
def cstr(o):
    e=d.find(b'\0',o); return d[o:e].decode('utf-8','replace')
def cmds(off):
    magic,cput,sub,ft,ncmds,sizeof,flags,res=struct.unpack_from('<IIIIIIII',d,off)
    o=off+32; out=[]
    for i in range(ncmds):
        cmd,sz=struct.unpack_from('<II',d,o); out.append((cmd,sz,o)); o+=sz
    return ft,out
entries=[]
for cmd,sz,o in cmds(0)[1]:
    if cmd==0x80000035:
        vm,fo=struct.unpack_from('<QQ',d,o+8); so,=struct.unpack_from('<I',d,o+24)
        entries.append((cstr(o+so),vm,fo))
def symbols(off):
    out=[]
    for cmd,sz,o in cmds(off)[1]:
        if cmd==0x2:
            symoff,nsyms,stroff,strsize=struct.unpack_from('<IIII',d,o+8)
            for i in range(nsyms):
                n_strx,n_type,n_sect,n_desc,n_value=struct.unpack_from('<IBBhQ',d,symoff+i*16)
                if n_strx: out.append((cstr(stroff+n_strx),n_type,n_sect,n_value))
    return out
WANT={'com.apple.kernel','com.apple.iokit.IOGraphicsFamily','com.apple.iokit.IOMobileGraphicsFamily','com.apple.iokit.IOAVFamily','com.apple.iokit.IOGPUFamily','com.apple.iokit.IOSurface'}
PAT=re.compile(r'IOMobileFramebuffer|IOFramebuffer|IODisplay|IOAVVideo|IOAVElement|PE_current_console|vc_progress_set|vc_pause|vc_progress|flush_dcache64|sendAsyncResult64WithOptions|OSKextLoadKextWithIdentifier|mach_continuous_time|kernel_thread_start|AppleParavirtDisplay|IOSurface.*(width|height|stride|format|memory)|hotPlug|swap_info_notify|relbufinfo')
for name,vm,fo in entries:
    if name not in WANT: continue
    syms=symbols(fo)
    defined=[s for s in syms if (s[1]&0x0e)!=0 and s[3]!=0]  # not N_UNDF
    print(f"== {name} fileoff={fo} syms={len(syms)} defined={len(defined)}")
    # metaclass classes defined
    metas=sorted(set(s[0] for s in defined if 'gMetaClassE' in s[0] or s[0].endswith('10gMetaClassE')))
    print(f"-- gMetaClass defined ({len(metas)}):")
    for m in metas: print("  "+m)
    hits=sorted(set(s[0] for s in defined if PAT.search(s[0])))
    print(f"-- pattern defined ({len(hits)}):")
    for h in hits: print("  "+h)
    undef=sorted(set(s[0] for s in syms if (s[1]&0x0e)==0 and PAT.search(s[0])))
    print(f"-- pattern undefined ({len(undef)}):")
    for h in undef: print("  "+h)
