#!/usr/bin/env python3
# 8-core IPI/SGI/Edge QEMU evidence runner. Host-side gdb RSP observation only:
# breakpoints log ArmCpu::signalCPU sender/target object pointers and counter
# variables; no guest memory writes, no skipped checks.
import socket,sys,time,struct,os,subprocess,shutil,json,hashlib
sys.path.insert(0,os.path.expanduser('archive/kernel-today-20261211/a-media'))
sys.path.insert(0,os.path.expanduser('archive/8cpu-rootcause-20261211'))
import harness
from syms import sym,BYNAME
label,args=sys.argv[1],sys.argv[2]
H=os.path.expanduser('~'); A=f'{H}/workspace/yudi-prep/kernel-today-20261211/a-media'; d=f'{A}/runs/{label}'
harness.make(label,args,kernel=f'{H}/workspace/yudi-prep/candidate-inputs/kernel-collection-26C5035r.macho',
             adt=f'{H}/workspace/yudi-prep/kernel-other-20261211/kernel-8cpu-qemu-EXPERIMENT.adt')
shutil.copy(f'{H}/workspace/yudi-prep/tools/rootfs/usr/share/AAVMF/AAVMF_VARS.fd',f'{d}/vars.fd')
for f in ('mon.sock','gdb.sock'):
    if os.path.exists(f'{d}/{f}'): os.remove(f'{d}/{f}')
BIN=f'{H}/workspace/yudi-prep/tools/bin'; T=f'{H}/workspace/yudi-prep/tools'
cmd=[f'{BIN}/qemu-system-aarch64','-M','virt,gic-version=3','-cpu','cortex-a710,cntfrq=100000','-m','4096','-smp','8',
 '-drive',f'if=pflash,format=raw,readonly=on,file={T}/rootfs/usr/share/AAVMF/AAVMF_CODE.no-secboot.fd',
 '-drive',f'if=pflash,format=raw,file={d}/vars.fd',
 '-drive',f'if=none,format=raw,file={d}/disk.img,id=hd0','-device','virtio-blk-pci,drive=hd0,romfile=',
 '-device','ramfb','-display','none','-serial',f'file:{d}/serial.log','-nic','none',
 '-qmp',f'unix:{d}/mon.sock,server,nowait','-no-reboot','-D',f'{d}/debug.log','-d','int,cpu_reset,guest_errors',
 '-gdb',f'unix:{d}/gdb.sock,server,nowait','-S']
open(f'{d}/command.txt','w').write(' '.join(cmd)+'\nargs='+args+'\n')
t0=time.time(); lf=open(f'{d}/qemu.log','wb'); p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT)
s=None
for _ in range(120):
    try: s=socket.socket(socket.AF_UNIX); s.connect(f'{d}/gdb.sock'); break
    except Exception: time.sleep(.5)
s.settimeout(900); buf=b''
def pkt():
    global buf
    while True:
        i=buf.find(b'$')
        if i>=0 and b'#' in buf[i:] and len(buf)>=buf.find(b'#',i)+3:
            j=buf.find(b'#',i); q=buf[i+1:j]; buf=buf[j+3:]; s.sendall(b'+'); return q
        x=s.recv(65536)
        if not x: raise EOFError
        buf+=x
def c(x):
    x=x.encode(); s.sendall(b'$'+x+b'#'+f"{sum(x)%256:02x}".encode()); return pkt()
def mem(a,n):
    a=(a&0xffffffffffff)|0xffff000000000000 if a>>48 else a
    r=c(f'm{a:x},{n:x}'); return None if r[:1]==b'E' else bytes.fromhex(r.decode())
def regs():
    g=c('g').decode(); return [struct.unpack('<Q',bytes.fromhex(g[i*16:i*16+16]))[0] for i in range(min(34,len(g)//16))]
def addr(n):
    # runtime copy is the higher (0xfffffff00b/00c...) entry, as in run21/22
    return max(v for v,o in BYNAME[n])
PANIC=addr('_panic'); ROOT=addr('_IOFindBSDRoot'); SIG=addr('__ZN6ArmCpu9signalCPUEP5IOCPU'); EDGE=addr('_ml_cpu_init_completed')
print('bps',hex(PANIC),hex(ROOT),hex(SIG),hex(EDGE),flush=True)
print(c('qSupported:multiprocess+;swbreak+;hwbreak+')[:120]); print('?',c('?'))
bps={PANIC:'panic',ROOT:'root',SIG:'signalCPU',EDGE:'ml_cpu_init_completed'}
for a,n in bps.items(): print(n,c(f'Z0,{a:x},4'),flush=True)
hits=[]; edge_hits=0; term=None; capped=False
while time.time()-t0<840:
    r=c('c'); v=regs(); pc=v[32]
    if pc==SIG and not capped:
        hits.append((r.decode(errors='replace'),v[0],v[1],v[30]))
        if len(hits)>=400:
            capped=True; print('signalCPU bp capped at 400, removing',c(f'z0,{SIG:x},4'),flush=True); continue
        c(f'z0,{SIG:x},4'); c('s'); c(f'Z0,{SIG:x},4'); continue
    if pc==EDGE:
        edge_hits+=1; print('EDGE hit',edge_hits,r,'lr',hex(v[30]),sym(v[30]),flush=True)
        c(f'z0,{EDGE:x},4'); c('s'); c(f'Z0,{EDGE:x},4'); continue
    term=(r,v); print('STOP',r,'pc',hex(pc),sym(pc),'lr',hex(v[30]),sym(v[30]),flush=True); break
self_hits=[h for h in hits if h[1]==h[2]]; cross=[h for h in hits if h[1]!=h[2]]
print(f'signalCPU hits={len(hits)} self={len(self_hits)} cross_object={len(cross)} edge_hits={edge_hits} capped={capped}')
for i,h in enumerate(hits[:30]): print(' hit',i,h[0],'sender',hex(h[1]),'target',hex(h[2]),'lr',sym(h[3]))
for i,h in enumerate(cross[:20]): print(' cross',i,h[0],'sender',hex(h[1]),'target',hex(h[2]),'lr',sym(h[3]))
print('distinct senders',len({h[1] for h in hits}),'distinct targets',len({h[2] for h in hits}))
if term and term[1][32]==PANIC:
    b=mem(term[1][0],300); print('panic x0str',b.split(b'\0')[0] if b else None)
    sp=mem(term[1][31],128)
    if sp:
        for k,x in enumerate(struct.unpack('<16Q',sp)): print(' stackarg',k,hex(x),sym(x))
for n,fmt in [('_armcpu_registered','<I'),('_armcpu_gic_ready','<I'),('_armcpu_smp_step','<8I'),('_armcpu_smp_fail','<8I'),
 ('_armcpu_smp_psci_rc','<8i'),('_armcpu_smp_running','<I'),('_armcpu_smp_conduit','<I'),('_armcpu_ipi_sent','<Q'),
 ('_armcpu_ipi_interrupts','<Q'),('_armcpu_timer_interrupts','<Q'),('_armcpu_core_timer','<8I'),('_armcpu_core_sgi','<8I'),
 ('_armcpu_cpu_init_completed','<I'),('_armcpu_gic_boot','<8I'),('_armcpu_irq_long_drains','<Q'),('_armcpu_irq_drain_most','<I'),('_armcpu_irq_phase','<I')]:
    a=addr(n); b=mem(a,struct.calcsize(fmt)); print(n,hex(a),struct.unpack(fmt,b) if b else None)
for t in range(1,9):
    if c(f'Hgp1.{t:x}')==b'OK':
        vv=regs(); print(f'vcpu{t-1} pc',hex(vv[32]),sym(vv[32]),'lr',sym(vv[30]))
# QMP pmemsave msgbuf window (same window as run17/20) then quit
q=socket.socket(socket.AF_UNIX); q.settimeout(30); q.connect(f'{d}/mon.sock'); f=q.makefile('rw'); f.readline()
def qmp(o):
    f.write(json.dumps(o)+'\n'); f.flush()
    while True:
        r=json.loads(f.readline())
        if 'return' in r or 'error' in r: return r
qmp({'execute':'qmp_capabilities'})
print('pmemsave',qmp({'execute':'human-monitor-command','arguments':{'command-line':f'pmemsave 1207959552 142606336 "{d}/window-head.bin"'}}))
print('quit',qmp({'execute':'quit'}))
rc=p.wait(timeout=30); el=time.time()-t0
open(f'{d}/exit','w').write(f'qemu rc={rc} elapsed={el:.1f}s\n'); print('qemu rc',rc,f'elapsed={el:.1f}s')
