import json, collections
p="[REDACTED_PATH]"
d=json.load(open(p))
def walk(x,prefix="",depth=0):
    if depth>4: return
    if isinstance(x,dict):
        print(prefix or "ROOT", "dict", len(x), "keys=", list(x.keys())[:60])
        for k,v in x.items():
            if isinstance(v,(dict,list)): walk(v, prefix+"/"+str(k), depth+1)
            else: print(" ",prefix+"/"+str(k), type(v).__name__, ("len="+str(len(v)) if isinstance(v,str) else ""))
    elif isinstance(x,list):
        print(prefix,"list",len(x),"types",collections.Counter(type(i).__name__ for i in x))
        if x and isinstance(x[0],(dict,list)): walk(x[0],prefix+"[0]",depth+1)
walk(d)
