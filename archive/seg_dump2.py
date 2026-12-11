import json
for n in ['v4proof', 'v4dec', 'v4uns', 'v4cold1', 'v4cold2', 'v4cold3', 'v4hot1', 'v4hot2', 'v4hot3']:
    try:
        d = json.load(open(f'/root/work-appos/{n}-progress.json'))
    except Exception as e:
        print(n, 'ERR', e); continue
    print(n, 'counts', d.get('counts'), 'verify', round(d.get('verify_seconds', 0), 4),
          'seg', {k: round(v, 4) for k, v in (d.get('segments') or {}).items()},
          'done', d.get('done'), 'stopped', d.get('stopped_reason'))
