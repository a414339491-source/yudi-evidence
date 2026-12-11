import plistlib, collections, pprint
d=open('[REDACTED_PATH]','rb').read()
pl=plistlib.loads(d[137838592:137838592+3964928].rstrip(b'\0'))
rows=[]
for e in pl['_PrelinkInfoDictionary']:
 for name,p in (e.get('IOKitPersonalities') or {}).items():
  rows.append((e['CFBundleIdentifier'],name,p))
print('total personalities',len(rows))
print('IOProviderClass counts:')
for k,v in collections.Counter(p.get('IOProviderClass') for _,_,p in rows).most_common(): print(' ',v,k)
print('\nMatch-key presence:')
keys=collections.Counter()
for _,_,p in rows:
 for k in p: keys[k]+=1
for k,v in keys.most_common(): print(' ',v,k)
print('\n=== personalities with IONameMatch/compatible/IOPlatformDevice/IOPCIDevice/IODeviceTree/IOACPI/device_type/IOPropertyMatch containing compatible/name ===')
for bid,name,p in rows:
 s=str(p)
 if any(k in p for k in ('IONameMatch','compatible','IODeviceTree')) or p.get('IOProviderClass') in ('IOPlatformDevice','IOPCIDevice','IOACPIPlatformDevice','IODTNVRAM','IOPlatformExpertDevice') or 'compatible' in s:
  print(bid,'|',name,'| class',p.get('IOClass'),'| provider',p.get('IOProviderClass'))
  for k in ('IONameMatch','compatible','IOPropertyMatch','IOResourceMatch','IODeviceTree','device_type','IONameMatched','IOParentMatch','IOPathMatch'):
   if k in p: print('   ',k,'=',repr(p[k])[:600])
print('\n=== ALL personalities compact (bundle | name | IOClass | provider) ===')
for bid,name,p in rows: print(f"{bid} | {name} | {p.get('IOClass')} | {p.get('IOProviderClass')}")
