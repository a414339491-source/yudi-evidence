"""Offline evidence gate only. No fetching, decryption, mounting, or bypass.
Values are compared in memory; callers should not log UUID/hash values."""
def evaluate(c, expected_uuid, expected_sha256, expected_bytes):
    r={}
    r['window_os']=c.get('window')=='OS'
    r['uuid_match']=str(c.get('volume_uuid','')).upper()==expected_uuid.upper()
    r['sha256_match']=str(c.get('image_sha256','')).lower()==expected_sha256.lower()
    r['sha256_recomputed_from_plaintext_payload']=c.get('sha256_recomputed') is True
    r['bytes_match']=c.get('image_bytes')==expected_bytes
    r['mountable_payload_present']=c.get('mountable_payload_present') is True
    r['traceable_legitimate_source']=c.get('traceable_legitimate_source') is True
    r['verification_scheme_adjudicated_and_preserved']=c.get('verification_scheme_adjudicated_and_preserved') is True
    run=c.get('run') or {}
    r['same_run_three_records']=bool(run.get('run_id')) and all(run.get(k) is True for k in
        ('system_volume_identity_match','verification_actually_passed','root_mount_success_return'))
    r['eligible_for_root_run_review']=all(r[k] for k in r if k!='same_run_three_records')
    r['upgrade_allowed']=r['eligible_for_root_run_review'] and r['same_run_three_records']
    return r
