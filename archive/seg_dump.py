import json
for n in ['v3proof', 'v3cold1', 'v3cold2', 'v3cold3', 'v3hot1', 'v3hot2', 'v3hot3']:
    try:
        d = json.load(open(f'/root/work-appos/{n}-progress.json'))
    except Exception as e:
        print(n, 'ERR', e); continue
    print(n, 'seg', d.get('segments'), 'verify', d.get('verify_seconds'),
          'counts', d.get('counts'), 'bytes', d.get('bytes'))
