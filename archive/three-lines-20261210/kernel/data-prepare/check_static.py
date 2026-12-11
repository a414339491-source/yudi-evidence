import pathlib,re,sys
d=pathlib.Path(__file__).parent
h=(d/'yudi_data_prepare_draft.h').read_text();c=(d/'yudi_data_prepare_draft.c').read_text()
both=h+c;checks=[
 ("no_register", "registerService()" not in c),
 ("no_publish_call", not re.search(r'\bpublish\w*\s*\(',c)),
 ("no_ready_global", "native_ram_block_ready" not in both),
 ("no_weak", "weak" not in c),
 ("no_write_member", not re.search(r'\(\*(write|erase|unmap)\)',h)),
 ("missing_explicit", c.count("YUDI_DATA_MISSING")>=2),
 ("presence_flags", all(x in h for x in ("hob_present","range_present","store_present","target_context_present","uuid_probe_present"))),
 ("dbr_gates", all(x in c for x in ('"DBRDISK1"',"4096","1ULL<<40","65536"))),
 ("zero_on_entry", "memset(out,0" in c),
 ("store_after_validation", c.index("memcmp(in->observed_volume_uuid") < c.index("ops->store_open(ops->ctx,logical")),
 ("close_on_small", "capacity<logical" in c and "store_close" in c),
 ("no_seed_pointer_kept", "const uint8_t *" not in h.split("yudi_data_prepared")[0].split("typedef struct {")[-1]),
 ("no_hardcoded_uuid", "73617248" not in both),
 ("no_pong", "Pong" not in both),
]
fails=0
for n,ok in checks:
 print(("PASS " if ok else "FAIL ")+n);fails+=not ok
print(f"TOTAL={len(checks)} FAILS={fails}");sys.exit(1 if fails else 0)
