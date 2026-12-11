import json,collections,re
d=json.load(open("[REDACTED_PATH]"))
for k in ['slots','checks']:
    for i in range(2):
        print(k,i,collections.Counter((len(r[i]), bool(re.fullmatch(r'0x[0-9a-fA-F]+',r[i])), bool(re.fullmatch(r'[0-9]+',r[i]))) for r in d[k]))
for k,v in d['names'].items():
    pass
for i in range(2):
    print('names',i,collections.Counter((len(r[i]), bool(re.fullmatch(r'0x[0-9a-fA-F]+',r[i]))) for r in d['names'].values()))
print('family_text lens',[len(x) for x in d['family_text']])
print('abi/build/base_slots',d['abi'],d['build'],d['base_slots'])
print('methods range',min(d['methods'].values()),max(d['methods'].values()),'unique',len(set(d['methods'].values())))
print('names count',len(d['names']),'caller_diversity',d['caller_diversity'])
# slot col1 uniqueness etc without values
print('slot col0 unique',len(set(r[0] for r in d['slots'])),'col1 unique',len(set(r[1] for r in d['slots'])))
print('check rows shapes',[(len(a),len(b)) for a,b in d['checks']])
# Are names values subset of slots?
slotset=set(tuple(r) for r in d['slots'])
print('names tuples in slots',sum(tuple(v) in slotset for v in d['names'].values()))
# methods indices correspond names?
print('methods keys in names',sum(k in d['names'] for k in d['methods']))
# offset groups counts only
for g in ['display','request','notify']:
    vals=d[g]; print(g,len(vals),'unique',len(set(vals.values())),'sorted_fields',sorted(vals,key=vals.get))
