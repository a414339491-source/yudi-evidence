import json,collections
d=json.load(open("[REDACTED_PATH]"))
print(list(d['names'].items())[:5])
print([(k,d['names'][k]) for k in list(d['methods'])[:5]])
print('prototypes sample',list(d['prototypes'].items())[:3])
print('checks second col charset',set(''.join(b for a,b in d['checks'])))
print('instance_size',d['instance_size'])
print('names col1 counter',collections.Counter(v[1] for v in d['names'].values()))
