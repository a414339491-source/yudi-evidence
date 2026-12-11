import json,hashlib,os,re,sys
B=os.path.expanduser("archive/cont-20261211-1424")
res=[]
def ck(n,c): res.append((n,bool(c)))
dbg=open(f"{B}/d-panic-headers/debug.h").read().splitlines()
raw=open(f"{B}/d-panic-headers/debug.h","rb").read()
ck("debug.h bytes 44627",len(raw)==44627)
ck("debug.h sha matches D",hashlib.sha256(raw).hexdigest()=="f000deaef2758c3a884fd7c2b3b3ca60056ea969338cab02709ccd8dec14d83c")
ck("flags decl L381 explicit uint64_t","__options_decl(eph_panic_flags_t, uint64_t" in dbg[380])
ck("version8 L405","CURRENT_VERSION 8" in dbg[404])
ck("osversion len32 L407","OSVERSION_LEN 32" in dbg[406])
st="\n".join(dbg[416:447])
ck("struct L417","struct embedded_panic_header {" in dbg[416])
ck("struct packed L447","__attribute__((packed))" in dbg[446])
ck("union packed L436","__attribute__((packed))" in dbg[435])
# fixed fields: (name,size) explicit u32/u64/char[] in released header
fixed=[("eph_magic",4),("eph_crc",4),("eph_version",4),
("eph_panic_log_offset",4),("eph_panic_log_len",4),("eph_stackshot_offset",4),
("eph_stackshot_len",4),("eph_other_log_offset",4),("eph_other_log_len",4),
("eph_os_version",32),("eph_macos_version",32),("eph_roots_installed",8),
("eph_ext_paniclog_offset",4),("eph_ext_paniclog_len",4),
("eph_panic_initiator_offset",4),("eph_panic_initiator_len",4),
("eph_device_target_type",16),("eph_device_model_type",32)]
ck("18 fixed fields all in struct",len(fixed)==18 and all(n in st for n,_ in fixed))
ck("fixed sum 172",sum(s for _,s in fixed)==172)
ck("char[16]/[32] literal","[16]" in st and "eph_device_model_type[32]" in st)
ck("bitfields 8+8+8+40=64",8+8+8+40==64 and ":40" in st)
ck("uuid field present, no typedef in debug.h","uuid_string_t eph_bootsessionuuid_string" in st and not re.search(r"typedef[^;]*uuid_string_t","\n".join(dbg)))
ck("no flexible array","[]" not in st)
# equations: total=172+F+N+U (+P for target sizeof); D: F=N=8 ->188+U
ck("D equation 172+8+8=188",172+8+8==188)
ck("225-188 residual 37 (implied only)",225-188==37)
ck("225 => F+N+U=53 if same fields",225-172==53)
# degeneracy: same total, different individual assumptions (synthetic)
sols=[(8,8,37),(4,8,41),(8,16,29),(8,8,33)]  # last needs P=4
ck("synthetic alt1 F4 also 225",172+4+8+41==225)
ck("synthetic alt2 union16 also 225",172+8+16+29==225)
ck("synthetic padding4 also 225",172+8+8+33+4==225)
ck("order permutation same total",sum(s for _,s in reversed(fixed))==172)
ck("residual positive integer: no arithmetic contradiction",225>188)
# PR entities
repo=json.load(open(f"{B}/raw-e/repo.json")); pr=json.load(open(f"{B}/raw-e/pr2-meta.json"))
meta=json.load(open(f"{B}/raw-e/pr2-comments-meta.json"))
tgt=json.load(open(f"{B}/raw-e/pr2-from-7612114769.json"))
ck("repo private",repo["private"] is True and repo["visibility"]=="private")
ck("PR2 open 929 comments",pr["state"]=="open" and pr["comments"]==929)
ck("comments 929 unique max=target",len(meta)==929 and len({c['id'] for c in meta})==929 and max(c['id'] for c in meta)==7612114769)
ck("no post after 7612114769",all(c['id']<=7612114769 for c in meta))
ck("target unedited 690 chars",len(tgt)==1 and tgt[0]["created_at"]==tgt[0]["updated_at"] and len(tgt[0]["body"])==690)
body=tgt[0]["body"]
ck("Dot says 225 packed field sum","225" in body and "packed" in body)
ck("Dot self-limits: not target sizeof","不能当目标构建 sizeof" in body)
ck("Dot self-limits: not capacity","也不是建议的日志区容量" in body)
ck("Dot post has no per-field table (no eph_ names)","eph_" not in body)
ck("Dot cites 3 headers incl unreleased uuid/_types",all(x in body for x in ("debug.h","uuid.h","_types.h")))
ck("Dot debug range L358-L421 != local struct L417-447","L358-L421" in body)
ck("Dot no version stated","版本 8" not in body and "version 8" not in body.lower())
iss=json.load(open(f"{B}/raw-e/issue1-meta.json")); ic=json.load(open(f"{B}/raw-e/issue1-comments-meta.json"))
ck("Issue1 7 comments max old",iss["comments"]==7 and max(c['id'] for c in ic)==7456335064)
# gate discipline synthetic: second-hand total must not close
def closes(ev): return ev.get("kind") in ("released_typedef","target_sizeof") and ev.get("hash")
ck("gate rejects Dot 225 alone",not closes({"kind":"secondhand_total","value":225}))
ck("gate rejects implied residual 37",not closes({"kind":"implied_residual","value":37}))
ck("gate shape accepts released typedef+hash (synthetic)",closes({"kind":"released_typedef","hash":"x"}))
ck("gate shape accepts target sizeof+hash (synthetic)",closes({"kind":"target_sizeof","hash":"x"}))
for n,c in res: print(("PASS " if c else "FAIL ")+n)
bad=[n for n,c in res if not c]
print(f"\n{len(res)-len(bad)}/{len(res)} passed; first failure: {bad[0] if bad else 'none'}")
sys.exit(1 if bad else 0)
