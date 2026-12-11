import re,sys
t=open(__file__.rsplit('/',1)[0]+'/report.txt').read()
items=[f'E{i}' for i in range(1,8)]+[f'F{i}' for i in range(1,10)]+[f'C{i}' for i in range(1,13)]
missing=[i for i in items if not re.search(r'\b'+i+r'\b',t)]
need=['DO NOT BOOT','集成0/4','三冲突','trust_ui_vm','ramoops_region','档2B','档1C','不顶替','7609530672']
missing+=[n for n in need if n not in t]
print(f"coverage {len(items)+len(need)-len(missing)}/{len(items)+len(need)} missing={missing}")
sys.exit(1 if missing else 0)
