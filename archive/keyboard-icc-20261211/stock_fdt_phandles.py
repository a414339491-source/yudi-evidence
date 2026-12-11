import struct,pathlib
data=(pathlib.Path.home()/"workspace/yudi-prep/stock-v14/vendor_boot.img").read_bytes()
off,size=22443540,480776  # Cape base[1] per se13-base-raw.txt
d=data[off:off+size]
u=lambda o: struct.unpack_from(">I",d,o)[0]
assert u(0)==0xd00dfeed, hex(u(0))
so,sto,ssz=u(8),u(12),u(36)
def cstr(o):
 e=d.index(b'\0',o); return d[o:e].decode()
path=[]; nodes={}; cur=None; i=so; end=so+ssz
while i<end:
 tok=u(i); i+=4
 if tok==1:
  name=cstr(i); i=(i+len(name)+1+3)&~3; path.append(name); cur="/".join(p for p in path if p) or "/"; nodes.setdefault(cur,{})
 elif tok==2: path.pop(); cur="/".join(p for p in path if p) or "/"
 elif tok==3:
  ln,no=u(i),u(i+4); i+=8; val=d[i:i+ln]; i=(i+ln+3)&~3
  nodes[cur][cstr(sto+no)]=val
 elif tok==9: break
ph={}
for p,props in nodes.items():
 for k in ('phandle','linux,phandle'):
  if k in props and len(props[k])==4: ph[struct.unpack(">I",props[k])[0]]=p
for x in [0xc0,0xc1,0x49,0xa7,0x46,0xe5,0x24]:
 p=ph.get(x,'?'); print(hex(x),p)
 if p in nodes:
  for k,v in nodes[p].items():
   if k in ('compatible','reg','#interconnect-cells','qcom,bcm-voters','status'):
    print('  ',k, v if k=='compatible' else [hex(struct.unpack_from(">I",v,j)[0]) for j in range(0,len(v)//4*4,4)])
# wrapper raw verify
w=[p for p in nodes if p.endswith('qupv3_1_geni_se@ac0000')][0]
print(w)
for k,v in nodes[w].items(): print(k, v if len(v)%4 or k.endswith(('names','compatible','status','dma')) else [hex(struct.unpack_from(">I",v,j)[0]) for j in range(0,len(v),4)])
