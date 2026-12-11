import plistlib, re, json, sys
d=open('[REDACTED_PATH]','rb').read()
s=d[137838592:137838592+3964928].rstrip(b'\0')
pl=plistlib.loads(s)
arr=pl['_PrelinkInfoDictionary']
print('prelink dict entries',len(arr), 'keys top', list(pl.keys()))
for e in arr:
    print('BUNDLE', e.get('CFBundleIdentifier'), '| ver', e.get('CFBundleVersion'), '| path', e.get('_PrelinkBundlePath'), '| exec?', '_PrelinkExecutableLoadAddr' in e, e.get('_PrelinkExecutableLoadAddr'))
print('\n=== PERSONALITIES (all bundles with IOKitPersonalities, summary) ===')
for e in arr:
    pers=e.get('IOKitPersonalities') or {}
    if pers: print(e.get('CFBundleIdentifier'), len(pers), list(pers.keys()))
