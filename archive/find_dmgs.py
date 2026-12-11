import os, hashlib, json
roots = ['/root', '/home']
found = []
for r in roots:
    for dp, dn, fn in os.walk(r):
        dn[:] = [d for d in dn if d not in ('.cache',)]
        for f in fn:
            if f.lower().endswith(('.dmg', '.img', '.aea')):
                p = os.path.join(dp, f)
                try: found.append((p, os.path.getsize(p)))
                except OSError: pass
print(json.dumps(found, indent=1))
