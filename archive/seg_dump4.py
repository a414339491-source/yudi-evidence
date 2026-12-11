import json
for n in ['v6proof', 'v6dec', 'v6cold1', 'v6cold2', 'v6cold3', 'v6hot1', 'v6hot2', 'v6hot3']:
    try:
        d = json.load(open(f'/root/work-appos/{n}-progress.json'))
    except Exception as e:
        print(n, 'ERR', e); continue
    print(n, 'counts', d.get('counts'), 'verify', round(d.get('verify_seconds', 0), 4),
          'seg', {k: round(v, 4) for k, v in (d.get('segments') or {}).items()}, 'done', d.get('done'))
