import json
for n in ['v5proof', 'v5dec', 'v5lay', 'v5alg', 'v5cold1', 'v5cold2', 'v5cold3', 'v5hot1', 'v5hot2', 'v5hot3']:
    try:
        d = json.load(open(f'/root/work-appos/{n}-progress.json'))
    except Exception as e:
        print(n, 'ERR', e); continue
    print(n, 'counts', d.get('counts'), 'verify', round(d.get('verify_seconds', 0), 4),
          'seg', {k: round(v, 4) for k, v in (d.get('segments') or {}).items()},
          'done', d.get('done'), 'stopped', d.get('stopped_reason'))
