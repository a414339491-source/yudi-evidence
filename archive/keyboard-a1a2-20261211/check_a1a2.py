#!/usr/bin/env python3
"""Read-only A1/A2 evidence check. No hardware, no writes except stdout."""
import hashlib, pathlib, re, struct, sys
H=pathlib.Path.home()/"workspace/yudi-prep"
ok=[]
def chk(name,cond,detail=""):
    ok.append(cond); print(f"{'PASS' if cond else 'FAIL'} {name} {detail}")
def parse(d):
    u=lambda o: struct.unpack_from(">I",d,o)[0]
    assert u(0)==0xd00dfeed
    so,sto,ssz=u(8),u(12),u(36)
    cstr=lambda o: d[o:d.index(b'\0',o)].decode()
    path=[];nodes={};cur="/";i=so
    while i<so+ssz:
        tok=u(i);i+=4
        if tok==1:
            n=cstr(i);i=(i+len(n)+1+3)&~3;path.append(n)
            cur="/".join(p for p in path if p) or "/";nodes.setdefault(cur,{})
        elif tok==2: path.pop();cur="/".join(p for p in path if p) or "/"
        elif tok==3:
            ln,no=u(i),u(i+4);i+=8;v=d[i:i+ln];i=(i+ln+3)&~3
            nodes[cur][cstr(sto+no)]=v
        elif tok==9: break
    return nodes
cells=lambda v:[struct.unpack_from(">I",v,j)[0] for j in range(0,len(v)//4*4,4)]
vb=(H/"stock-v14/vendor_boot.img").read_bytes()
bases=[(21962752,480788),(22443540,480776),(22924316,480824)]  # se13-base-raw.txt
wraps=["qupv3_0_geni_se@9c0000","qupv3_1_geni_se@ac0000","qupv3_2_geni_se@8c0000"]
seen=[]
for bi,(off,size) in enumerate(bases):
    d=vb[off:off+size]; n=parse(d)
    ph={}
    for p,pr in n.items():
        for k in ("phandle","linux,phandle"):
            if k in pr and len(pr[k])==4: ph[cells(pr[k])[0]]=p
    row={}
    for w in wraps:
        p=[x for x in n if x.endswith(w)][0]; pr=n[p]
        ic=cells(pr["interconnects"])  # 3 paths x (ph,id,ph,id), 1 cell
        names=pr["interconnect-names"].rstrip(b"\0").decode().split("\0")
        paths={}
        for j,nm in enumerate(names):
            a=ic[j*4:j*4+4]
            paths[nm]=(ph[a[0]],a[1],ph[a[2]],a[3])
        row[w]=paths
        print(f"base[{bi}] {w} iommu={[hex(x) for x in cells(pr['iommus'])]}",
              {k:(v[0].split('/')[-1],hex(v[1]),v[2].split('/')[-1],hex(v[3])) for k,v in paths.items()})
    seen.append(row)
    s=[row[w]["snoc-llcc"] for w in wraps]; ddr=[row[w]["qup-ddr"] for w in wraps]
    chk(f"base{bi} snoc provider",all(x[0].endswith("interconnect@1680000") and x[2].endswith("interconnect@19100000") for x in s))
    chk(f"base{bi} _1 id distinct, _0==_2", s[0][1]==s[2][1] and s[1][1]!=s[0][1],
        f"_0={hex(s[0][1])} _1={hex(s[1][1])} _2={hex(s[2][1])} slave={hex(s[1][3])}")
    chk(f"base{bi} ddr _1 aggre1@16e0000 _0/_2 aggre2@1700000",
        ddr[1][0].endswith("interconnect@16e0000") and all(ddr[j][0].endswith("interconnect@1700000") for j in (0,2)))
chk("3 bases wrapper paths identical", seen[0]==seen[1]==seen[2])
# yudi overlay DTB in stock-v14: any interconnects override at all?
ov=parse((H/"stock-v14/yudi-board.dtb").read_bytes())
icnodes=[p for p,pr in ov.items() if "interconnects" in pr]
print("overlay interconnects nodes:",icnodes)
chk("overlay no qupv3 wrapper node", not any("qupv3" in p and "geni_se@" in p for p in ov))
# official MiCode source (ref/, commit pinned in report)
src=(H/"keyboard-a1a2-20261211/ref/waipio-qupv3.dtsi.txt").read_text()
def block(label):
    i=src.index(label); return src[i:src.index("};",i)]
b0,b1,b2=block("qupv3_0:"),block("qupv3_1:"),block("qupv3_2:")
chk("official _1 A1+aggre1+iommu0x43", "MASTER_A1NOC_SNOC" in b1 and "&aggre1_noc MASTER_QUP_1" in b1 and "0x43 0x0" in b1 and "MASTER_A2NOC" not in b1)
chk("official _0/_2 A2+aggre2", all("MASTER_A2NOC_SNOC" in b and "aggre2_noc" in b for b in (b0,b2)))
cape=(H/"pr-follow-20261211-1202/cape.dtsi").read_text()
chk("cape.dtsi includes waipio-qupv3", '#include "waipio-qupv3.dtsi"' in cape)
y=(H/"pr-follow-20261211-1202/yudi-sm8475.dtsi").read_text()
c=(H/"pr-follow-20261211-1202/xiaomi-sm8475-common.dtsi").read_text()
chk("yudi/common no &qupv3_1 wrapper override", not re.search(r"&qupv3_[012]\s*\{",y+c))
i=y.index("&qupv3_se13_i2c"); se13=y[i:y.index("&qupv3_se13_spi",i)]
chk("yudi se13_i2c no interconnects", "interconnect" not in se13)
# upstream P only: SN2 name mapping
sm=(H/"keyboard-icc2-20261211/ref/sm8450.c.txt").read_text()
chk("P sm8450 SN2=qnm_aggre1 SN3=qnm_aggre2",
    bool(re.search(r'\.name = "SN2",\s+\.num_nodes = 1,\s+\.nodes = \{ &qnm_aggre1_noc \}',sm)) and
    bool(re.search(r'\.name = "SN3",\s+\.num_nodes = 1,\s+\.nodes = \{ &qnm_aggre2_noc \}',sm)))
print(f"{sum(ok)}/{len(ok)} PASS")
sys.exit(0 if all(ok) else 1)
