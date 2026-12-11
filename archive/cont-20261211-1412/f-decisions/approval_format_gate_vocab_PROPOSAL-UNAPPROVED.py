#!/usr/bin/env python3
"""UNAPPROVED PROPOSAL (F, isolated, not adopted): vocab patch draft.
Offline format gate for the 2026-12-11 owner-approval unique-format DRAFT.

No device, network, or subprocess use. This checks text format and the
pinned card file's three values only. It cannot verify a signature, who
wrote the text, validity in time, or owner intent, so a pass is never an
approval and never authorizes connecting a device.

Checkbox order is pinned to owner-approval-unique-format-draft-20261211.txt
(11 boxes): 0, 1, BATTERY_READ, 1-SWITCH, 1B, 1C, 2, 2-RETURN,
SCOPE_PRE_ONLY, SCOPE_INCL_POST, OWNER_PRESENT. Any reordered future draft
needs a new version of this gate, adjudicated with the draft.
"""
import hashlib
import os
import re
import sys
from datetime import datetime

ORDER = ["0", "1", "BATTERY_READ", "1-SWITCH", "1B", "1C", "2",
         "2-RETURN", "SCOPE_PRE_ONLY", "SCOPE_INCL_POST", "OWNER_PRESENT"]
TIER_BOXES = ["0", "1", "1-SWITCH", "1B", "1C", "2", "2-RETURN"]
KEYS = ["APPROVAL_ID", "TIERS", "BATTERY_MIN_PERCENT", "CARD_FULL_PATH",
        "CARD_BYTES", "CARD_SHA256", "VALID_FROM", "VALID_UNTIL",
        "MAX_SESSIONS", "SCOPE_PRE_POST", "BATTERY_READ"]


def stop(rc, msg):
    print("STOP " + msg)
    return rc


def main(argv):
    drill = "--drill-synthetic" in argv
    args = [a for a in argv[1:] if a != "--drill-synthetic"]
    if len(args) != 1:
        return stop(2, "usage: approval_format_gate.py [--drill-synthetic] FILE")
    if not os.path.isfile(args[0]):
        return stop(20, "STOP0 approval file missing; do not connect any device")
    text = open(args[0], encoding="utf-8").read()
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    synthetic = first.startswith("SYNTHETIC")
    if synthetic and not drill:
        return stop(20, "synthetic/unapproved sample refused outside drill mode")
    if drill and not synthetic:
        return stop(20, "drill mode requires a SYNTHETIC first line")

    boxes = [m.group(1) for m in re.finditer(r"\[(x|X)?\]", text)]
    if len(boxes) != 11:
        return stop(22, "checkbox count %d != 11 (draft order unknown)" % len(boxes))
    ticked = {ORDER[i] for i, b in enumerate(boxes) if b}
    if not ticked:
        return stop(21, "STOP0 no checkbox ticked; unapproved, do not connect any device")

    head = {}
    for key in KEYS:
        hits = re.findall(r"(?m)^%s=(.*)$" % key, text)
        if len(hits) != 1:
            return stop(23, "machine-head %s occurs %d times, need exactly 1"
                        % (key, len(hits)))
        head[key] = hits[0].strip()

    for key in ("CARD_FULL_PATH", "CARD_BYTES", "CARD_SHA256"):
        if not head[key] or set(head[key]) == {"_"}:
            return stop(24, "card three-values incomplete: %s blank" % key)
    if not head["CARD_BYTES"].isdigit() or int(head["CARD_BYTES"]) <= 0:
        return stop(25, "CARD_BYTES not a positive integer")
    if not re.fullmatch(r"[0-9a-f]{64}", head["CARD_SHA256"]):
        return stop(25, "CARD_SHA256 not full 64-hex lowercase")

    for key in KEYS:
        if not head[key] or set(head[key]) == {"_"}:
            return stop(23, "machine-head %s blank" % key)
    if not head["BATTERY_MIN_PERCENT"].isdigit() or \
            not 1 <= int(head["BATTERY_MIN_PERCENT"]) <= 100:
        return stop(23, "BATTERY_MIN_PERCENT not an integer in 1..100")
    if not head["MAX_SESSIONS"].isdigit() or int(head["MAX_SESSIONS"]) <= 0:
        return stop(23, "MAX_SESSIONS not a positive integer")

    tiers = [t.strip() for t in head["TIERS"].split(",") if t.strip()]
    if len(tiers) != len(set(tiers)) or any(t not in TIER_BOXES for t in tiers):
        return stop(26, "TIERS has duplicate/unknown/unapproved code: %r" % tiers)
    if set(tiers) != ticked & set(TIER_BOXES):
        return stop(27, "TIERS %r != ticked tiers %r"
                    % (tiers, sorted(ticked & set(TIER_BOXES))))
    scope = ticked & {"SCOPE_PRE_ONLY", "SCOPE_INCL_POST"}
    if len(scope) != 1:
        return stop(28, "scope boxes ticked=%d, need exactly 1" % len(scope))
    # PROPOSAL #10: closed vocab + checkbox consistency (rc33-36 new)
    want = "PRE_ONLY" if scope == {"SCOPE_PRE_ONLY"} else "PRE_AND_POST"
    if head["SCOPE_PRE_POST"] not in ("PRE_ONLY", "PRE_AND_POST"):
        return stop(33, "SCOPE_PRE_POST not in PRE_ONLY|PRE_AND_POST")
    if head["SCOPE_PRE_POST"] != want:
        return stop(33, "SCOPE_PRE_POST contradicts ticked scope box")
    if head["BATTERY_READ"] not in ("YES", "NO"):
        return stop(34, "BATTERY_READ not YES|NO")
    if (head["BATTERY_READ"] == "YES") != ("BATTERY_READ" in ticked):
        return stop(34, "BATTERY_READ contradicts checkbox")
    vals = {}
    for k in ("VALID_FROM", "VALID_UNTIL"):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\+08:00", head[k]):
            return stop(35, k + " not YYYY-MM-DDTHH:MM+08:00")
        try: vals[k] = datetime.strptime(head[k], "%Y-%m-%dT%H:%M%z")
        except ValueError: return stop(35, k + " invalid calendar date/time")
    if not vals["VALID_FROM"] < vals["VALID_UNTIL"]:
        return stop(36, "VALID_FROM must be before VALID_UNTIL")
    if "2" in ticked and "OWNER_PRESENT" not in ticked:
        return stop(29, "tier 2 ticked without owner-present box")

    path = head["CARD_FULL_PATH"]
    if not os.path.isfile(path):
        return stop(30, "pinned card path does not exist here: " + path)
    data = open(path, "rb").read()
    if len(data) != int(head["CARD_BYTES"]):
        return stop(31, "card bytes mismatch %d != %s" % (len(data), head["CARD_BYTES"]))
    digest = hashlib.sha256(data).hexdigest()
    if digest != head["CARD_SHA256"]:
        return stop(32, "card sha256 mismatch " + digest)

    print("PASS format-only dry-run: signature/identity/time NOT verified; "
          "this is not an approval; device_actions_run=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
