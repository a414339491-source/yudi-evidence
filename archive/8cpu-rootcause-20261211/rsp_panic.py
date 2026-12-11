import socket,sys,time,struct
sys.path.insert(0,'[REDACTED_PATH]')
from syms import sym,BYNAME
sock=sys.argv[1]
s=None
for _ in range(600):
 try: s=socket.socket(socket.AF_UNIX); s.connect(sock); break
 except Exception: time.sleep(.5)
s.settimeout(600); buf=b''
def pkt():
 global buf
 while True:
  i=buf.find(b'$')
  if i>=0 and b'#' in buf[i:] and len(buf)>=buf.find(b'#',i)+3:
   j=buf.find(b'#',i); p=buf[i+1:j]; buf=buf[j+3:]; s.sendall(b'+'); return p
  x=s.recv(65536)
  if not x: raise EOFError
  buf+=x
def cmd(c):
 c=c.encode(); s.sendall(b'$'+c+b'#'+f"{sum(c)%256:02x}".encode()); return pkt()
def mem(a,n):
 a=(a&0xffffffffffff)|0xffff000000000000 if a>>48 else a
 r=cmd(f'm{a:x},{n:x}')
 return None if r[:1]==b'E' else bytes.fromhex(r.decode())
def cstr(a):
 b=mem(a,256); return b.split(b'\0')[0] if b else None
def regs():
 g=cmd('g').decode(); v=[struct.unpack('<Q',bytes.fromhex(g[i*16:i*16+16]))[0] for i in range(min(34,len(g)//16))]
 return v
def show(tag):
 v=regs(); names=[f'x{i}' for i in range(31)]+['sp','pc','cpsr']
 print(tag,flush=True)
 for n,x in zip(names,v): print(' ',n,hex(x),sym(x))
 print('  x0str',cstr(v[0]))
 # Darwin arm64 variadics on stack; also x1..x7 candidates
 cand=list(v[1:8])
 sp=mem(v[31],128)
 if sp: cand+=list(struct.unpack('<16Q',sp))
 for k,x in enumerate(cand):
  print('  arg',k,hex(x),sym(x),'str',cstr(x) if x>0xffff000000000000 else '')
 fp=v[29]
 for k in range(24):
  b=mem(fp,16)
  if not b: print('  frame err'); break
  nxt,lr=struct.unpack('<QQ',b); print('  frame',k,'fp',hex(fp),'lr',hex(lr),sym(lr))
  if not nxt or nxt==fp: break
  fp=nxt
 return v
def vars_():
 for n,fmt in [('_armcpu_smp_step','<8I'),('_armcpu_smp_fail','<8I'),('_armcpu_smp_psci_rc','<8i'),('_armcpu_smp_running','<I'),('_armcpu_smp_conduit','<I'),('_armcpu_ipi_sent','<Q'),('_armcpu_timer_interrupts','<Q'),('_armcpu_core_timer','<8I'),('_armcpu_core_sgi','<8I'),('_armcpu_irq_phase','<I')]:
  a=BYNAME[n][0][0]; b=mem(a,struct.calcsize(fmt)); print(n,hex(a),struct.unpack(fmt,b) if b else None)
print(cmd('qSupported:multiprocess+;swbreak+;hwbreak+')[:200],flush=True)
print('?',cmd('?'),flush=True)
PANIC=0xfffffff00c254b78; TRAP=0xfffffff00b975310
ROOT=0xfffffff00c1bcf44
for a,n in [(PANIC,'_panic'),(TRAP,'_DebuggerTrapWithState'),(ROOT,'_IOFindBSDRoot')]: print(n,cmd(f'Z0,{a:x},4'),flush=True)
for rnd in range(4):
 r=cmd('c'); print('STOP',rnd,r,flush=True)
 v=show('stopped-thread'); vars_()
 print('threads',cmd('qfThreadInfo'),cmd('qsThreadInfo'),flush=True)
 pc=v[32]
 if pc in (PANIC,TRAP,ROOT):
  # snapshot every vCPU via Hg (thread ids p01.01.. in multiprocess; try both forms)
  for t in range(1,9):
   rr=cmd(f'Hgp1.{t:x}')
   if rr!=b'OK': rr=cmd(f'Hg{t:x}')
   print('select',t,rr)
   if rr==b'OK':
    vv=regs(); print(f' vcpu{t-1} pc',hex(vv[32]),sym(vv[32]),'lr',hex(vv[30]),sym(vv[30]),'fp',hex(vv[29]),'sp',hex(vv[31]),'x0',hex(vv[0]),'x1',hex(vv[1]))
    fp=vv[29]
    for k in range(12):
     b=mem(fp,16)
     if not b: break
     nxt,lr=struct.unpack('<QQ',b); print('   frame',k,hex(lr),sym(lr))
     if not nxt or nxt==fp: break
     fp=nxt
  print('remove',cmd(f'z0,{pc:x},4'),flush=True)
  if pc in (TRAP,ROOT): break
 else: break
print('detach-continue')
try: print(cmd('D'))
except Exception as e: print(e)
