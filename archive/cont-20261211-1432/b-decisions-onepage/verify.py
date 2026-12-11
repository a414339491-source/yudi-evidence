import re,hashlib,pathlib,sys
p=pathlib.Path(__file__).parent/'decisions-onepage-recommended-UNAPPROVED.txt'
b=p.read_bytes(); t=b.decode('utf-8'); lines=t.splitlines()
checks=[]
def c(n,ok,d=''): checks.append((n,bool(ok),d))
c('empty_boxes_33',t.count('[]')==33,t.count('[]'))
c('filled_0',not re.search(r'\[[xXvV]\]|[☑✓✔■]',t))
c('star_recommend_11',t.count('★推荐')==11,t.count('★推荐'))
c('one_page_le60_lines',len(lines)<=60,len(lines))
ids=['#9 ','#10 ','#13 ','#7 ','#12 ','#11 ','#8/PIN_MODE','#14a','#14b','#21 ','#29 ']
# item rows start with digit)
rows=[l for l in lines if re.match(r'^\d+\) ',l)]
c('items_11',len(rows)==11,len(rows))
c('order',all(ids[i] in rows[i] for i in range(11)),[r[:14] for r in rows])
opt=[l for l in lines if '[]' in l]
c('option_lines_11_each3',len(opt)==11 and all(l.count('[]')==3 for l in opt),[l.count('[]') for l in opt])
c('star_each_option_line',all(l.count('★推荐')==1 for l in opt))
c('no_ruling_consequence_11',t.count('不裁')==11,t.count('不裁'))
c('reason_11',t.count('理由：')==11,t.count('理由：'))
for s in ['UNAPPROVED','DO NOT BOOT','四前置0/4','可刷0/1','停点0','签名放宽STOP','不选变体','电量阈值____%','签名____','PIN_MODE','16/16']:
    c('has_'+s,s in t)
c('battery_no_digit',not re.search(r'电量阈值\s*\d',t))
c('pin_ABC',all(x in t for x in ['[]A 专机','[]B 本机','[]C 双钉']))
c('rec_pin_A','★推荐 []A 专机' in t)
c('rec_7c','★推荐 []c 按1-3' in t)
c('no_approval_claim','不等于解锁批准' in t)
# source cross-check: original still 33 empty
src=pathlib.Path.home()/'workspace/yudi-prep/cont-20261211-1412/f-decisions/decision-checkbox-UNAPPROVED.txt'
s=src.read_text(encoding='utf-8'); c('src_33_empty_0_filled',s.count('[]')==33 and not re.search(r'\[[xX]\]',s))
fails=[x for x in checks if not x[1]]
for n,ok,d in checks: print(('PASS' if ok else 'FAIL'),n,d)
print(f"ran={len(checks)} passed={len(checks)-len(fails)} failed={len(fails)} first_error={fails[0][0] if fails else 'none'}")
print(f"file bytes={len(b)} lines={len(lines)} sha256={hashlib.sha256(b).hexdigest()}")
sys.exit(1 if fails else 0)
