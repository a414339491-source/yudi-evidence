import pathlib,re
base=pathlib.Path.home()/"workspace/yudi-prep"; allf=[]
for b in ["1424","1432","1439","1446"]:
 r=base/f"cont-20261211-{b}"; fs=[p for p in r.rglob("*") if p.is_file() and "__pycache__" not in str(p)]; allf+=fs
 print(b,"files",len(fs),"reports",len([p for p in fs if 'report' in p.name]),"raw",len([p for p in fs if '/raw-' in str(p)]))
print("total",len(allf))
keys=["CONFIG_XNU_DT_PANIC_REGION","CONFIG_XNU_SOURCE_STORAGE_TABLES","CONFIG_XNU_SOURCE_STORAGE","CONFIG_XNU_OWNER_ROOT_AUDIT","CONFIG_XNU_OWNER_ROOT_TRUST","CONFIG_XNU_NATIVE_RAM_BLOCK","CONFIG_XNU_OWNER_CACHE_MOUNT","CONFIG_XNU_OWNER_CACHE_STARTUP","CONFIG_XNU_OWNER_BOOT_MANIFEST","CONFIG_XNU_OWNER_UNION_SYSTEMOS","CONFIG_XNU_EXTRA_LD_ARCHIVES"]
for k in keys:
 hits=[]
 for p in allf:
  n=len(re.findall(re.escape(k)+r"(?![A-Z_])",p.read_bytes().decode(errors='ignore')))
  if n:hits.append((str(p.relative_to(base)),n))
 print(k,hits)
for ext in (".a",".o",".efi",".img",".bin",".d"):
 print(ext,[str(p.relative_to(base)) for p in allf if p.suffix==ext])
