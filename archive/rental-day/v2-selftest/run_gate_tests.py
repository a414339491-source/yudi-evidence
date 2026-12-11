#!/usr/bin/env python3
"""Gate tests for image_writer_v2.build_candidate_image.

The shipped module constants are NOT modified on disk; tests that need the
digest gate to pass patch LOCKED_VOLUME_SHA384 in-process to the dummy
inputs' real SHA-384s (standard unit-test practice). Test E runs the CLI
as a subprocess with the real locked digests and must fail.
"""
import hashlib, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(HERE)
sys.path.insert(0, PACK)
import image_writer_v2 as w

def sha384(p):
    return hashlib.sha384(open(p, 'rb').read()).hexdigest()

results = []
def record(name, ok, detail):
    results.append((name, ok, detail))
    print(f'{"PASS" if ok else "FAIL"} {name}: {detail}')

POS = os.path.join(HERE, 'work-pos')
real_locked = dict(w.LOCKED_VOLUME_SHA384)
dummy_locked = {'OS': sha384(os.path.join(POS, 'inputs', 'OS.dmg')),
                'SystemOS': sha384(os.path.join(POS, 'inputs', 'SystemOS.dmg'))}

# --- Test A: correct digests -> output written; ADT placed at plan path ---
w.LOCKED_VOLUME_SHA384 = dummy_locked
out_a = os.path.join(HERE, 'gate-positive.img')
if os.path.exists(out_a): os.unlink(out_a)
try:
    h, n, adt_h = w.build_candidate_image(POS, PACK, out_a)
    ok = os.path.isfile(out_a)
    record('A-positive-writes', ok, f'{n} bytes sha256 {h} adt sha256 {adt_h}')
    want_adt = hashlib.sha256(open(os.path.join(POS, 'inputs', 'kernel-collection.macho.adt'), 'rb').read()).hexdigest()
    record('A-adt-digest-returned', adt_h == want_adt, f'returned {adt_h} == input {want_adt}')
except w.GateFail as e:
    record('A-positive-writes', False, f'unexpected GateFail: {e}')

# --- Test B: ONE volume digest wrong (SystemOS left at real locked value) ---
w.LOCKED_VOLUME_SHA384 = {'OS': dummy_locked['OS'], 'SystemOS': real_locked['SystemOS']}
out_b = os.path.join(HERE, 'gate-wrongdigest.img')
if os.path.exists(out_b): os.unlink(out_b)
try:
    w.build_candidate_image(POS, PACK, out_b)
    record('B-wrong-digest-fails', False, 'no GateFail raised')
except w.GateFail as e:
    record('B-wrong-digest-fails', not os.path.exists(out_b) and 'SystemOS' in str(e) and 'SHA-384 mismatch' in str(e),
           f'GateFail: {e}; output exists: {os.path.exists(out_b)}')

# --- Test C: missing SystemOS volume input -> fail, no output ---
w.LOCKED_VOLUME_SHA384 = dummy_locked
out_c = os.path.join(HERE, 'gate-missing-volume.img')
if os.path.exists(out_c): os.unlink(out_c)
try:
    w.build_candidate_image(os.path.join(HERE, 'work-missvol'), PACK, out_c)
    record('C-missing-volume-fails', False, 'no GateFail raised')
except w.GateFail as e:
    record('C-missing-volume-fails', not os.path.exists(out_c) and 'missing input: SystemOS volume' in str(e),
           f'GateFail: {e}; output exists: {os.path.exists(out_c)}')

# --- Test D: missing ADT input (digests patched to pass) -> fail, no output ---
out_d = os.path.join(HERE, 'gate-missing-adt.img')
if os.path.exists(out_d): os.unlink(out_d)
try:
    w.build_candidate_image(os.path.join(HERE, 'work-missadt'), PACK, out_d)
    record('D-missing-adt-fails', False, 'no GateFail raised')
except w.GateFail as e:
    record('D-missing-adt-fails', not os.path.exists(out_d) and 'missing input: ADT sidecar' in str(e),
           f'GateFail: {e}; output exists: {os.path.exists(out_d)}')

# --- Test E: CLI subprocess with REAL locked digests + dummy volumes -> exit 2, no output ---
w.LOCKED_VOLUME_SHA384 = real_locked
out_e = os.path.join(HERE, 'gate-cli-real-locked.img')
if os.path.exists(out_e): os.unlink(out_e)
p = subprocess.run([sys.executable, os.path.join(PACK, 'image_writer_v2.py'), 'candidate', POS, PACK, out_e],
                   capture_output=True, text=True)
record('E-cli-real-locked-fails', p.returncode == 2 and not os.path.exists(out_e) and 'GATE-FAIL' in p.stderr,
       f'rc={p.returncode} stderr={p.stderr.strip()!r} output exists: {os.path.exists(out_e)}')

bad = [r for r in results if not r[1]]
print(f'GATE TESTS: {len(results) - len(bad)}/{len(results)} passed')
sys.exit(1 if bad else 0)
