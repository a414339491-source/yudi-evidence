import struct,sys,hashlib,re
def parse(d):
 magic,total,os_,ostr,orsv,ver,last,bc,szstr,szst=struct.unpack('>10I',d[:40]); assert magic==0xd00dfeed,(hex(magic))
 def cs(o):
  e=d.index(b'\0',o); return d[o:e].decode('utf-8','replace')
 pos=os_; path=[]; nodes={}
 while pos<os_+szst:
  tok,=struct.unpack('>I',d[pos:pos+4]);pos+=4
  if tok==1:
   n=cs(pos);pos+=len(n)+1;pos=(pos+3)&~3;path.append(n);nodes.setdefault('/'.join(path),{})
  elif tok==2: path.pop()
  elif tok==3:
   ln,no=struct.unpack('>2I',d[pos:pos+8]);pos+=8;v=d[pos:pos+ln];pos+=ln;pos=(pos+3)&~3
   nodes['/'.join(path)][cs(ostr+no)]=v
  elif tok==9: break
  elif tok==4: pass
 return nodes
def cells(v): return list(struct.unpack('>%dI'%(len(v)//4),v[:len(v)//4*4])) if len(v)>=4 else []
def isstr(v):
 if not v: return False
 try: s=v.decode()
 except: return False
 return 32<=v[0]<127 and all(32<=ord(c)<127 or c=='\0' for c in s) and v.endswith(b'\0')
def show(nodes,ph,p):
 print(f"\n== {p}")
 for k,v in nodes.get(p,{}).items():
  if isstr(v): print(f"  {k} = {v.rstrip(bytes(1)).decode().split(chr(0))!r}")
  elif len(v)==0: print(f"  {k} (flag)")
  else:
   c=cells(v); tg=[ph[x] for x in c if x in ph] if ('supply' in k or k in ('iommus','usb-phy','extcon','usb-repeater','target','clocks','resets','pinctrl-0','qcom,wrapper-core','reset-gpio','gpios','interconnects')) else []
   print(f"  {k} = {[hex(x) for x in c]}"+(f"  -> {tg}" if tg else ""))
def phmap(nodes):
 ph={}
 for p,pr in nodes.items():
  for k in ('phandle','linux,phandle'):
   if k in pr: ph[cells(pr[k])[0]]=p
 return ph
