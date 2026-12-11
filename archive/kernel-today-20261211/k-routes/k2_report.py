#!/usr/bin/env python3
import sys,pickle,plistlib
sys.path.insert(0,'[REDACTED_PATH]')
from k2_syms import entries,d
pl=plistlib.loads(d[137838592:137838592+3964928].rstrip(b'\0'))
defined=pickle.load(open('/tmp/k2-defined.pkl','rb'))
head=open('[REDACTED_PATH]').read()
out=[head]
out.append('\n附录 A fileset 成员（80，LC_FILESET_ENTRY 实读；vmaddr/fileoff）\n')
for n,v,f in entries: out.append(f'{n} {v:#x} {f}\n')
out.append('\n附录 B prelink bundle（87；版本/personality 数；- = 无 IOKitPersonalities 键，0 = 空字典）\n')
for e in pl['_PrelinkInfoDictionary']:
 p=e.get('IOKitPersonalities')
 out.append(f"{e['CFBundleIdentifier']} v{e.get('CFBundleVersion')} pers={'-' if p is None else len(p)}\n")
out.append('\n附录 C 存储/总线相关成员自有类（gMetaClass 定义符号，n_type N_SECT 且值非零；引用父类已剔）\n')
for k in defined:
 if any(x in k for x in ['IOStorage','DiskImages','IOPCI','IOSCSI','IOUSBMass','AppleUSBXHCI','apfs','Effaceable','AppleUSBXDCI','IOUSBHostFamily','hfs','lifs']):
  out.append(f"{k} ({len(defined[k][0])}): {', '.join(defined[k][0])}\n")
out.append('\n附录 D 全部 prelink personality（188；bundle | 名称 | IOClass | IOProviderClass | IONameMatch）\n')
for e in pl['_PrelinkInfoDictionary']:
 for name,p in (e.get('IOKitPersonalities') or {}).items():
  out.append(f"{e['CFBundleIdentifier']} | {name} | {p.get('IOClass')} | {p.get('IOProviderClass')} | {p.get('IONameMatch','')}\n")
open('[REDACTED_PATH]','w').write(''.join(out))
print('ok')
