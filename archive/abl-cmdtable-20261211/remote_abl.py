#!/usr/bin/env python3
"""Read-only HTTP-range extraction of ONLY the 'abl' partition from the
in-case stock OTA zip recorded in stock-v14/stock-manifest.json.
No decompilation, no key extraction, no device contact. payload.bin must
be STORED in zip; partition ops REPLACE/REPLACE_BZ/REPLACE_XZ only.
Verifies payload manifest signature field presence is NOT checked; instead
partition sha256 from manifest is verified after assembly."""
import struct, sys, urllib.request, hashlib, bz2, lzma, json, os

URL="https://cdnorg.d.miui.com/V14.0.3.0.TMHCNXM/miui_YUDI_V14.0.3.0.TMHCNXM_791c025ae6_13.0.zip"
SIZE=5809342803
def fetch(a,b):  # inclusive
    r=urllib.request.Request(URL,headers={"Range":f"bytes={a}-{b}"})
    with urllib.request.urlopen(r,timeout=60) as f:
        assert f.status==206, f.status
        d=f.read()
    assert len(d)==b-a+1,(len(d),b-a+1)
    return d

# --- zip EOCD / zip64 ---
tail=fetch(SIZE-65536,SIZE-1)
i=tail.rfind(b"PK\x05\x06"); assert i>=0
cd_size,cd_off=struct.unpack_from("<II",tail,i+12)
if cd_off==0xFFFFFFFF or cd_size==0xFFFFFFFF:
    j=tail.rfind(b"PK\x06\x07"); assert j>=0
    z64off=struct.unpack_from("<Q",tail,j+8)[0]
    z=fetch(z64off,z64off+55); assert z[:4]==b"PK\x06\x06"
    cd_size,cd_off=struct.unpack_from("<QQ",z,40)
print("central dir",cd_off,cd_size)
cd=fetch(cd_off,cd_off+cd_size-1)
entries={}; p=0
while p<len(cd) and cd[p:p+4]==b"PK\x01\x02":
    method,=struct.unpack_from("<H",cd,p+10)
    csize,usize=struct.unpack_from("<II",cd,p+20)
    nl,el,cl=struct.unpack_from("<HHH",cd,p+28)
    lho,=struct.unpack_from("<I",cd,p+42)
    name=cd[p+46:p+46+nl].decode()
    extra=cd[p+46+nl:p+46+nl+el]; q=0; vals=[usize,csize,lho]
    while q+4<=len(extra):
        tag,sz=struct.unpack_from("<HH",extra,q)
        if tag==1:
            body=extra[q+4:q+4+sz]; k=0
            for idx in range(3):
                if vals[idx]==0xFFFFFFFF:
                    vals[idx],=struct.unpack_from("<Q",body,k); k+=8
        q+=4+sz
    entries[name]=dict(method=method,usize=vals[0],csize=vals[1],lho=vals[2])
    p+=46+nl+el+cl
print(json.dumps(entries,indent=1))
e=entries.get("payload.bin") or entries[[k for k in entries if k.endswith("payload.bin")][0]]
assert e["method"]==0, f"payload not stored: {e}"
lh=fetch(e["lho"],e["lho"]+29); assert lh[:4]==b"PK\x03\x04"
nl,el=struct.unpack_from("<HH",lh,26)
pay_off=e["lho"]+30+nl+el
print("payload_off",pay_off,"payload_size",e["usize"])

# --- payload header ---
h=fetch(pay_off,pay_off+23)
assert h[:4]==b"CrAU",h[:4]
ver,man_size=struct.unpack_from(">QQ",h,4)
sig_size,=struct.unpack_from(">I",h,20)
print("payload ver",ver,"manifest",man_size,"sig",sig_size)
man=fetch(pay_off+24,pay_off+24+man_size-1)
data_off=pay_off+24+man_size+sig_size
open(os.path.join(os.path.dirname(__file__),"manifest.bin"),"wb").write(man)

# --- generic protobuf ---
def varint(b,p):
    r=s=0
    while True:
        x=b[p]; p+=1; r|=(x&0x7f)<<s; s+=7
        if not x&0x80: return r,p
def parse(b):
    out=[]; p=0
    while p<len(b):
        tag,p=varint(b,p); f,w=tag>>3,tag&7
        if w==0: v,p=varint(b,p)
        elif w==2:
            n,p=varint(b,p); v=b[p:p+n]; p+=n
        elif w==5: v=b[p:p+4]; p+=4
        elif w==1: v=b[p:p+8]; p+=8
        else: raise ValueError(w)
        out.append((f,w,v))
    return out
def fields(b):
    d={}
    for f,w,v in parse(b): d.setdefault(f,[]).append(v)
    return d

m=fields(man)
block=m.get(3,[4096])[0]
print("manifest fields",{k:len(v) for k,v in m.items()},"block_size",block)
# DeltaArchiveManifest: 13=partitions (PartitionUpdate)
parts={}
for raw in m.get(13,[]):
    pu=fields(raw); name=pu[1][0].decode()
    parts[name]=pu
print("partitions",sorted(parts))
assert "abl" in parts
pu=parts["abl"]
# PartitionUpdate: 1 name,2 run_post_install,3 post_install_path,4 filesystem_type,
# 5 new_partition_signature?,6 old_partition_info,7 new_partition_info,8 operations,9 post_install_optional,10 hash_tree_data_extent...
info=fields(pu[7][0])  # PartitionInfo:1 size,2 hash
psize=info[1][0]; phash=info[2][0].hex() if 2 in info else None
print("abl size",psize,"manifest sha256",phash,"ops",len(pu.get(8,[])))
img=bytearray(psize)
# InstallOperation:1 type,2 data_offset,3 data_length,4 src_extents,5 src_length,6 dst_extents,7 dst_length,8 data_sha256_hash
for raw in pu.get(8,[]):
    op=fields(raw); t=op[1][0]
    dsts=[]
    for er in op.get(6,[]):
        ex=fields(er); dsts.append((ex.get(1,[0])[0],ex.get(2,[0])[0]))
    if t==6:  # ZERO
        continue
    assert t in (0,1,8), f"unsupported op {t}"  # REPLACE, REPLACE_BZ, REPLACE_XZ
    do,dl=op[2][0],op[3][0]
    blob=fetch(data_off+do,data_off+do+dl-1)
    if 8 in op: assert hashlib.sha256(blob).hexdigest()==op[8][0].hex(),"op hash"
    data=blob if t==0 else bz2.decompress(blob) if t==1 else lzma.decompress(blob)
    pos=0
    for sb,nb in dsts:
        n=nb*block; chunk=data[pos:pos+n]; pos+=n
        end=min(sb*block+len(chunk),psize)
        img[sb*block:end]=chunk[:end-sb*block]
    print("op type",t,"data",dl,"->",len(data),"dst",dsts)
sha=hashlib.sha256(img).hexdigest()
print("abl assembled",len(img),sha,"match_manifest",sha==phash)
assert phash is None or sha==phash
out=os.path.join(os.path.dirname(__file__),"abl.img")
open(out,"wb").write(img)
print("wrote",out)
