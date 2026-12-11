import plistlib, pprint, sys
d=open('[REDACTED_PATH]','rb').read()
pl=plistlib.loads(d[137838592:137838592+3964928].rstrip(b'\0'))
arr=pl['_PrelinkInfoDictionary']
want=sys.argv[1:]
def clean(x):
    if isinstance(x,bytes): return f'<{len(x)}B {x.hex()[:80]}>'
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
    if isinstance(x,list): return [clean(v) for v in x]
    return x
for e in arr:
    bid=e.get('CFBundleIdentifier','')
    if want and not any(w.lower() in bid.lower() for w in want): continue
    print('\n=====',bid,'keys=',list(e.keys()))
    for k in ('OSBundleLibraries','IOKitPersonalities','OSBundleRequired','_PrelinkBundlePath','CFBundleVersion'):
        if k in e:
            print('--',k); pprint.pp(clean(e[k]),width=140)
