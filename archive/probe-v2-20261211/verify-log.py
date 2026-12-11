import re,sys
raw=open(sys.argv[1],'rb').read().decode('utf-8','replace')
lines=[l.rstrip('\r') for l in raw.split('\n')]
s=next(i for i,l in enumerate(lines) if l.startswith('[probe-v2/start]'))
c=next(i for i,l in enumerate(lines) if l.startswith('[probe-v2/check]'))
content=[l for l in lines[s:c] if not l.startswith('-- page:')]
h=2166136261
for l in content:
 for b in (l+'\n').encode(): h=((h^b)*16777619)&0xffffffff
print(f"content_lines_before_check={len(content)} fnv1a32=0x{h:x}")
print("check_line:",lines[c]); print("end_line:",lines[c+1])
