import json,re,hashlib
from pathlib import Path
H=Path.home()/"workspace/yudi-prep"; D=H/"pr-follow-20261211-1202"
t=(D/"cape-reserved-memory.dtsi").read_text()
t=re.sub(r'//[^\n]*','',t); t=re.sub(r'/\*.*?\*/','',t,flags=re.S)
off={}
for m in re.finditer(r'(\w+):\s*([\w@]+)\s*\{(.*?)\};',t,re.S):
    name,body=m.group(2),m.group(3)
    r=re.search(r'\breg\s*=\s*<([^>]+)>',body)
    off[name]=dict(nomap='no-map' in body, reg=tuple(int(x,0) for x in r.group(1).split()) if r else None,
                   size=(lambda s:int(s.group(1).split()[1],0) if s else None)(re.search(r'\bsize\s*=\s*<([^>]+)>',body)))
s=(H/"stock-dtb-source-20261210/stock-dtb-source-evidence-20261210.txt").read_text()
i=s.index('{\n  "/reserved-memory"'); obj,_=json.JSONDecoder().raw_decode(s[i:])
stock={}
for p,pr in obj.items():
    if p=="/reserved-memory": continue
    stock[p.split("/")[-1]]=dict(nomap="no-map" in pr, reg=tuple(int(x,16) for x in pr["reg"]) if "reg" in pr else None)
print(f"official cape-reserved nodes={len(off)} fixed_reg={sum(v['reg'] is not None for v in off.values())} no_reg={sum(v['reg'] is None for v in off.values())}")
print(f"stock V14 base nodes={len(stock)} fixed_reg={sum(v['reg'] is not None for v in stock.values())} no_reg={sum(v['reg'] is None for v in stock.values())}")
common=set(off)&set(stock); print(f"common={len(common)} official_only={sorted(set(off)-set(stock))} stock_only_count={len(set(stock)-set(off))}")
print("stock_only=",sorted(set(stock)-set(off)))
diff=[]
for n in sorted(common):
    if off[n]['reg']!=stock[n]['reg'] or off[n]['nomap']!=stock[n]['nomap']:
        diff.append((n,off[n],stock[n]))
print(f"common differing reg/nomap={len(diff)}")
for n,a,b in diff: print(" DIFF",n,"official",a,"stock",b)
print("official no-reg:",[(n,v) for n,v in off.items() if v['reg'] is None])
print("stock no-reg names:",sorted(n for n,v in stock.items() if v['reg'] is None))
# overlay identity
print("\nOVERLAY:\n"+(D/"yudi-sm8475-pm8008-overlay.dts").read_text())
print("msm official dec 530,531,540 =",[hex(x) for x in (530,531,540)],"entry40 in record 0x213,0x21c,0x212 same_set=",{530,531,540}=={0x213,0x21c,0x212})
cape=(D/"cape.dtsi").read_text()
m=re.search(r'ramoops_mem: ramoops_region \{(.*?)\};',cape,re.S); print("cape ramoops body:",m.group(1).strip() if m else None)
# packaging
boot=196608*1024; vb=98304*1024; fd=33554432; shim=33554576; k=142655488; nat=24853664; efi=108544
for label,total in [("FD+collection uncompressed",fd+k),("FD-bootshim+collection",shim+k),("FD+collection+UniXNU.efi",fd+k+efi),("existing boot-yudi.img",6731776)]:
    print(f"{label}={total} boot192MiB={boot} remainder={boot-total} fits_arithmetic={total<=boot}")
print(f"vendor_boot template={vb} dtbo={24576*1024} recovery_template_unknown_here OS+SystemOS={[REDACTED]+2917138432} +4GiBData={[REDACTED]+2917138432+4*1024**3} prior_total_with_ESP_GPT=21777891840")
# hashes python (second method)
files=[H/"kernel-today-20261211/t-yudi-registration/product/kernel.macho",
       H/"fw-rebuild-20261210/artifacts/SM8475_UEFI.fd",H/"fw-rebuild-20261210/artifacts/boot-yudi.img",
       H/"independent-unixnu-20261210/UniXNU.efi"]
import os
print("product dir:",os.listdir(H/"kernel-today-20261211/t-yudi-registration/product"))
for f in files:
    if f.exists(): print(f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest(),f)
    else: print("MISSING",f)

# forbidden/dynamic table (static only; blank != available)
lines=["FIXED FORBIDDEN (stock V14 base 36 reg, official cape 36/36 same reg+no-map; mpss status=disabled in yudi overlay but NOT freed)"]
for n,v in sorted(stock.items(), key=lambda kv:(kv[1]['reg'][1] if kv[1]['reg'] else 0)):
    if v['reg']: lines.append(f"{n} base=0x{((v['reg'][0]<<32)|v['reg'][1]):X} size=0x{((v['reg'][2]<<32)|v['reg'][3]):X} no_map={v['nomap']}")
lines += ["entry40/ramoops base=0xA7000000 size=0x400000 (official xiaomi-sm8475-common.dtsi exact)",
"entry40/cont_splash base=0xB8000000 size=0x2B00000 (not in fetched official files)",
"entry40/disp_rdump base=0xB8000000 size=0x1400000 (2-cell, overlaps splash; not in fetched official files)",
"","DYNAMIC / NO STATIC REG (unknown placement, blank != available)"]
lines += sorted(n for n,v in stock.items() if v['reg'] is None)
(D/"forbidden-dynamic-table.txt").write_text("\n".join(lines)+"\n")
print("table written",len(lines))
