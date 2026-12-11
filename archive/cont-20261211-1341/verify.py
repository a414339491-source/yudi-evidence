import json,hashlib,pathlib
base=pathlib.Path.home()/'workspace/yudi-prep'
files=[
'continue-20261211-1309/a-office-delivery/report.txt','continue-20261211-1309/b-pr-report.txt','continue-20261211-1309/c-usb-u2/report.txt','continue-20261211-1309/d-rollback-align/report.txt','continue-20261211-1309/e-usb-consumer/report.txt','continue-20261211-1309/f-dt-candidates/report.txt',
'continue-20261211-1325/a-report.txt','continue-20261211-1325/b-pr-report.txt','continue-20261211-1325/c-rollback-report.txt',
'cont-20261211-1329/a-pr/report.txt','cont-20261211-1329/b-unlock-drill/report.txt','cont-20261211-1329/c-display-usb/report.txt',
'cont-20261211-1334-a-pr/report.txt','cont-20261211-1334-b-card-v3/report.txt','usb-gates-20261211-1334/report.txt','cont-20261211-1337-d-pr/report.txt','usb-probe-20261211-batch2e/report.txt']
pr=json.load(open(base/'cont-20261211-1341/raw/pr2-comments.json'))
bodies={c['id']:c['body'] for c in pr if c['id']>7610659283}
allb='\n'.join(bodies.values())
ok=0
for rel in files:
 p=base/rel; d=p.read_bytes(); h=hashlib.sha256(d).hexdigest(); m=h in allb; ok+=m
 print(f"{rel} {len(d)} {h} claimed_hash_in_PR={m}")
print(f"TOTAL {ok}/{len(files)}")
# raw evidence hashes
for p in sorted((base/'cont-20261211-1341/raw').glob('*')):
 d=p.read_bytes(); print(f"RAW {p.name} {len(d)} {hashlib.sha256(d).hexdigest()}")
# comment body hashes (utf8) for traceability
for c in sorted([x for x in pr if x['id']>7610659283],key=lambda x:x['id']):
 d=c['body'].encode(); print(f"POST {c['id']} {c['created_at']} body_bytes={len(d)} sha256={hashlib.sha256(d).hexdigest()}")
