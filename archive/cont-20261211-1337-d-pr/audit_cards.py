import hashlib, pathlib, re, json
base=pathlib.Path.home()/"workspace/yudi-prep"
files={
 "v2":base/"unlock-rehearsal-20261211/batch2/05-reboot-archiving-and-command-card.txt",
 "v3":base/"cont-20261211-1329/b-unlock-drill/command-card-v3-drill.txt",
 "do_not_execute_note":base/"cont-20261211-1334-a-pr/old-command-card-DO-NOT-EXECUTE.txt",
 "fixed_generator":base/"cont-20261211-1329/b-unlock-drill/make_1b_commands_fixed.py",
 "drill":base/"cont-20261211-1329/b-unlock-drill/unlock_drill.py",
 "unique_review":base/"pr-follow-20261211-batch2/unique-review-and-bat-audit-20261211.txt",
}
out={}
for k,p in files.items():
 b=p.read_bytes(); t=b.decode('utf-8',errors='replace')
 lines=t.splitlines()
 out[k]=dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
  lines=len(lines),crlf=b.count(b'\r\n'),cr_cr_lf=b.count(b'\r\r\n'),
  bare_lf=b.count(b'\n')-b.count(b'\r\n'),bom=b.startswith(b'\xef\xbb\xbf'),
  ascii=all(x<128 for x in b),rem=sum(x.startswith('REM') for x in lines),
  errorlevel=t.count('errorlevel=%ERRORLEVEL%'),
  unapproved=('UNAPPROVED' in t or '未批准' in t),
  gap_lines=sum('GAP:' in x for x in lines))
 # safety scan non-REM lines only, counts not commands
 non=[x for x in lines if x.strip() and not x.startswith('REM')]
 out[k]['non_rem']=len(non)
 out[k]['danger_tokens_nonrem']={w:sum(w in x.lower() for x in non) for w in [' flash ',' erase ',' boot ',' reboot',' oem ','unlock.exe','miunlock']}
print(json.dumps(out,ensure_ascii=False,indent=2))
assert out['v2']['sha256']=='1a4f7ea90c60ae1f0ed9ba3f8598df28c33f236769e11429e2741d4ea551e821'
assert out['v3']['sha256']=='d9312baad79ceea87934d2804ea03ce4034c6cd2a8e820df58633798522d93a0'
assert out['v3']['ascii'] and out['v3']['cr_cr_lf']==0 and out['v3']['bare_lf']==0
print('AUDIT PASS')
