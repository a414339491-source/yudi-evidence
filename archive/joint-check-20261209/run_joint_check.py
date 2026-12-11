#!/usr/bin/env python3
"""JOINT-CHECK runner — orchestration chain with the layout-fix writer swapped
in IN-PROCESS ONLY. New file for the 2026-12-09 joint check; not booked.

What this does, and nothing more:
  1. Loads gpt-xcheck-20261209/round2/image_writer_v2_layoutfix_draft.py and
     registers it in sys.modules under the name 'image_writer_v2'.
  2. Loads rental-day/assemble-v2-draft.py (the thin orchestration draft).
     Its top-level `import image_writer_v2 as w` therefore binds to the
     layout-fix module object — the orchestration's step 2 calls the FIXED
     writer's build_candidate_image, and its `w.GateFail` is the fix draft's
     own exception class. No file on disk is modified: the frozen
     image_writer_v2.py is never imported, never patched; both drafts are
     only read.
  3. Invokes the orchestration's main() in --sample mode against
     v2-selftest/work-pos (synthetic inputs; the in-process
     LOCKED_VOLUME_SHA384 override is the orchestration draft's own
     --sample technique, applied here to the fix module's constant).
     The product is a SYNTHETIC SAMPLE, not a formal candidate.
"""
import importlib.util, os, sys

HOME = os.path.expanduser('~')
RENTAL = os.path.join(HOME, 'workspace/yudi-prep/rental-day')
FIX = os.path.join(HOME, 'workspace/yudi-prep/gpt-xcheck-20261209/round2/'
                        'image_writer_v2_layoutfix_draft.py')
DRAFT = os.path.join(RENTAL, 'assemble-v2-draft.py')
OUTDIR = os.path.dirname(os.path.abspath(__file__))

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

def main():
    print('*** JOINT CHECK: assemble-v2-draft orchestration + '
          'image_writer_v2_layoutfix_draft writer ***')
    print('*** writer substitution is IN-PROCESS ONLY (sys.modules); '
          'no disk file is modified. ***')
    print('*** --sample mode: synthetic inputs, in-process digest override; '
          'product is a SYNTHETIC SAMPLE. ***')
    fix = load('image_writer_v2', FIX)
    print(f'writer module bound as image_writer_v2: {fix.__file__}')
    draft = load('assemble_v2_draft', DRAFT)
    assert draft.w is fix, 'orchestration did not bind to the layout-fix writer'
    print('orchestration draft.w is the layout-fix module: confirmed')
    workdir = os.path.join(RENTAL, 'v2-selftest', 'work-pos')
    out = os.path.join(OUTDIR, 'joint-product.img')
    try:
        rc = draft.main(['assemble-v2-draft.py', '--sample', workdir, RENTAL, out])
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else 1
    print(f'JOINT RUNNER: orchestration exit code {rc}')
    return rc or 0

if __name__ == '__main__':
    sys.exit(main())
