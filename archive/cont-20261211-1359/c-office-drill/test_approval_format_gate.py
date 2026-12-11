#!/usr/bin/env python3
"""Synthetic no-device tests for approval_format_gate.py.

Every sample starts SYNTHETIC/UNAPPROVED and authorizes nothing. Dates,
thresholds and ids below are drill fixtures, not recommendations.
"""
import hashlib, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, "approval_format_gate.py")
LABELS = ["0", "1", "BATTERY_READ", "1-SWITCH", "1B", "1C", "2",
          "2-RETURN", "SCOPE_PRE_ONLY", "SCOPE_INCL_POST", "OWNER_PRESENT"]
results = []

def run(name, path, want_rc, needle, drill=True):
    cmd = [sys.executable, G] + (["--drill-synthetic"] if drill else []) + [path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    ok = r.returncode == want_rc and needle in r.stdout
    results.append(ok)
    last = (r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]
    print("%s %s rc=%d :: %s" % ("PASS" if ok else "FAIL", name, r.returncode, last))

with tempfile.TemporaryDirectory() as t:
    blob = os.path.join(t, "synthetic-card.bin")
    other = os.path.join(t, "synthetic-other-same-size.bin")
    open(blob, "wb").write(b"SYNTHETIC-CARD-0123456789")
    open(other, "wb").write(b"SYNTHETIC-OTHER-123456789")  # same byte count
    assert os.path.getsize(blob) == os.path.getsize(other)
    h = hashlib.sha256(open(blob, "rb").read()).hexdigest()
    n = os.path.getsize(blob)

    def sample(name, ticks=("1", "2", "SCOPE_PRE_ONLY", "OWNER_PRESENT"),
               drop_box=False, **over):
        head = dict(APPROVAL_ID="SYNTHETIC-DRILL-NOT-AN-APPROVAL", TIERS="1,2",
                    BATTERY_MIN_PERCENT="99", CARD_FULL_PATH=blob,
                    CARD_BYTES=str(n), CARD_SHA256=h,
                    VALID_FROM="2099-01-01", VALID_UNTIL="2099-01-02",
                    MAX_SESSIONS="1", SCOPE_PRE_POST="SYNTHETIC-PRE")
        head.update(over)
        lines = ["SYNTHETIC/UNAPPROVED DRILL SAMPLE - authorizes nothing"]
        lines += ["%s=%s" % kv for kv in head.items()]
        labels = LABELS[:-1] if drop_box else LABELS
        lines += ["[%s] %s" % ("x" if x in ticks else "", x) for x in labels]
        p = os.path.join(t, name + ".txt")
        open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        return p

    good = sample("good")
    run("synthetic-format-ok", good, 0, "not an approval")
    run("synthetic-refused-without-drill-flag", good, 20, "refused", drill=False)
    run("empty-checkboxes", sample("empty", ticks=()), 21, "no checkbox ticked")
    run("box-count-wrong", sample("count", drop_box=True), 22, "checkbox count 10")
    run("missing-card-path", sample("nopath", CARD_FULL_PATH=""), 24, "CARD_FULL_PATH blank")
    run("missing-card-bytes", sample("nobytes", CARD_BYTES=""), 24, "CARD_BYTES blank")
    run("missing-card-sha", sample("nosha", CARD_SHA256=""), 24, "CARD_SHA256 blank")
    run("short-sha", sample("short", CARD_SHA256=h[:12]), 25, "64-hex")
    run("hash-mismatch", sample("badhash", CARD_SHA256="0" * 64), 32, "sha256 mismatch")
    run("same-size-wrong-file", sample("wrong", CARD_FULL_PATH=other), 32, "sha256 mismatch")
    run("bytes-mismatch", sample("badbytes", CARD_BYTES=str(n + 1)), 31, "bytes mismatch")
    run("card-path-nonexistent",
        sample("gone", CARD_FULL_PATH=os.path.join(t, "nope.bin")), 30, "does not exist")
    run("tiers-unapproved-2b", sample("t2b", TIERS="1,2,2B"), 26, "unapproved code")
    run("tiers-rollback", sample("trb", TIERS="1,ROLLBACK"), 26, "unapproved code")
    run("tiers-vs-ticks-mismatch", sample("tmix", TIERS="1"), 27, "!= ticked tiers")
    run("scope-none", sample("s0", ticks=("1", "2", "OWNER_PRESENT")), 28, "exactly 1")
    run("scope-both", sample("s2", ticks=("1", "2", "SCOPE_PRE_ONLY",
         "SCOPE_INCL_POST", "OWNER_PRESENT")), 28, "exactly 1")
    run("tier2-owner-absent", sample("absent", ticks=("1", "2", "SCOPE_PRE_ONLY")),
        29, "owner-present")
    run("battery-blank", sample("bat", BATTERY_MIN_PERCENT=""), 23, "BATTERY_MIN_PERCENT blank")
    run("approval-id-blank", sample("aid", APPROVAL_ID=""), 23, "APPROVAL_ID blank")
    run("max-sessions-zero", sample("ms0", MAX_SESSIONS="0"), 23, "MAX_SESSIONS")
    run("missing-file-stop0", os.path.join(t, "no-approval.txt"), 20, "STOP0")

print("TOTAL %d/%d" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
