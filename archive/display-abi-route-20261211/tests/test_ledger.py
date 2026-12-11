import json,re,pathlib
r=pathlib.Path(__file__).resolve().parents[1]
d=json.loads((r/'ledger.json').read_text()); h=(r/'src/YudiDisplayBindings.h').read_text()
c=[]
def ck(x): c.append(bool(x))
items={i['id']:i for i in d['items']}
ck(len(d['items'])==17); ck(d['gate_open'] is False); ck(not d['kernel_compiled']); ck(not d['run'])
ck(items['offsets-24']['supplied']==0 and items['offsets-24']['grade']=='X')
ck(items['kernel-268-targets']['supplied']==0)
ck(sum(items[k]['declared'] for k in ('bindings-iosurface-8','bindings-family-5','bindings-ioav-3'))==16)
ck(items['bindings-legacy-body-4']['grade']=='X')
ck(len(re.findall(r'^[\w\* ]*native_legacy_\w+\(',h,re.M))==16)
ck('__asm__' not in h); ck('0x' not in h); ck('offsetof' not in h); ck('vtable' in h)  # word only in warning
ck(all(i['grade'] in 'ABCX' for i in d['items']))
ck(items['upstream-fixture']['supplied'] is False)
ck('kAbiGateOpen = false' in h)
print(f"ledger tests {sum(c)}/{len(c)}"); raise SystemExit(0 if all(c) else 1)
