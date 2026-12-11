# yudi rollback safety draft - DRY RUN PRINTER ONLY (2026-12-11, task B)
# Hard closed by construction: no device tool name, no child-process or
# system or network or file-writing capability, no code that turns the plan
# table below into a command. Any execution-style argument is refused at
# the entry point, before anything else happens. There is no flag, no
# environment variable and no config file that opens this. A future real
# version would be a different file, separately reviewed and approved.
# Design: b-rollback-safety-design-20261211.txt (same directory).
# Plan order is copied from the audited stock script structure only;
# unresolved items stay marked unresolved, nothing is guessed.

import sys

EXECUTION_HARD_CLOSED = True

GATES = [
    ("G0", "Tom written rollback approval in PR (variant, package hash, validity, count, battery threshold)"),
    ("G1", "anti manual gate: explicit digit <= 1 seen by Tom; empty/non-digit/>1 refuses; no default"),
    ("G2", "full package SHA-256 rechecked + per-image byte/hash manifest reviewed in advance"),
    ("G3", "identity: product exactly yudi, not userspace, single pinned device, model evidence per approval"),
    ("G4", "partition check: every planned target present on this unit, suffix and size compared"),
    ("G5", "tool pinned by absolute path, version and file hash; direct cable; log dir; recording on"),
    ("G6", "battery at approved threshold, on power, zero-write recovery tried first and recorded"),
    ("G7", "plan closed: crc pair, 27 suffixes/mapping, misc/logfs/storsec/rescue consequences reviewed"),
    ("G8", "red lines: plan vs blacklist zero hits; lock scripts never run; persist zero references"),
]

# (step, audited lines, category, target as audited, note)
PLAN = [
    ("S0", "L1-2", "query", "product", "raised to gate G3"),
    ("S1", "L4-11", "gate", "anti", "stock empty-default abolished; manual G1 only"),
    ("S2", "L13-16", "write", "UNRESOLVED-crc-pair", "targets not in audit summary; extract verbatim, do not guess"),
    ("S3", "L17", "erase", "boot_ab", ""),
    ("S4-01", "L18-44", "write", "abl", "exact suffix unresolved"),
    ("S4-02", "L18-44", "write", "xbl", "exact suffix unresolved"),
    ("S4-03", "L18-44", "write", "xbl_config", "exact suffix unresolved"),
    ("S4-04", "L18-44", "write", "shrm", "exact suffix unresolved"),
    ("S4-05", "L18-44", "write", "aop", "exact suffix unresolved"),
    ("S4-06", "L18-44", "write", "aop_config", "exact suffix unresolved"),
    ("S4-07", "L18-44", "write", "tz", "exact suffix unresolved"),
    ("S4-08", "L18-44", "write", "devcfg", "exact suffix unresolved"),
    ("S4-09", "L18-44", "write", "featenabler", "exact suffix unresolved"),
    ("S4-10", "L18-44", "write", "hyp", "exact suffix unresolved"),
    ("S4-11", "L18-44", "write", "uefi", "exact suffix unresolved"),
    ("S4-12", "L18-44", "write", "uefisecapp", "exact suffix unresolved"),
    ("S4-13", "L18-44", "write", "modem", "exact suffix unresolved"),
    ("S4-14", "L18-44", "write", "bluetooth", "exact suffix unresolved"),
    ("S4-15", "L18-44", "write", "dsp", "exact suffix unresolved"),
    ("S4-16", "L18-44", "write", "keymaster", "exact suffix unresolved"),
    ("S4-17", "L18-44", "write", "qupfw", "exact suffix unresolved"),
    ("S4-18", "L18-44", "write", "multiimgoem", "exact suffix unresolved"),
    ("S4-19", "L18-44", "write", "multiimgqti", "exact suffix unresolved"),
    ("S4-20", "L18-44", "write", "cpucp", "exact suffix unresolved"),
    ("S4-21", "L18-44", "write", "rtice", "exact suffix unresolved"),
    ("S4-22", "L18-44", "write", "logfs", "suffix unresolved; consequences unreviewed"),
    ("S4-23", "L18-44", "write", "rescue", "suffix unresolved; consequences unreviewed"),
    ("S4-24", "L18-44", "write", "storsec", "suffix unresolved; whole-package only, never alone"),
    ("S4-25", "L18-44", "write", "toolsfv", "exact suffix unresolved"),
    ("S4-26", "L18-44", "write", "xbl_ramdump", "exact suffix unresolved"),
    ("S4-27", "L18-44", "write", "xbl_sc_test_mode", "exact suffix unresolved"),
    ("S5a", "L45-46", "erase", "imagefv_ab", ""),
    ("S5b", "L45-46", "write", "imagefv_ab", ""),
    ("S6-1", "L47-51", "write", "super", "sparse expanded-size rule must be pre-reviewed"),
    ("S6-2", "L47-51", "write", "vendor_boot_ab", ""),
    ("S6-3", "L47-51", "write", "dtbo_ab", ""),
    ("S6-4", "L47-51", "write", "vbmeta_ab", ""),
    ("S6-5", "L47-51", "write", "vbmeta_system_ab", ""),
    ("S7a", "L52-54", "erase", "metadata", "full variant only; absent in except-storage"),
    ("S7b", "L52-54", "write", "metadata", "full variant only"),
    ("S7c", "L52-54", "write", "userdata", "full variant only; wipes data"),
    ("S8-1", "L55-59", "write", "vm-bootsys_ab", ""),
    ("S8-2", "L55-59", "write", "cust", ""),
    ("S8-3", "L55-59", "write", "recovery_ab", ""),
    ("S8-4", "L55-59", "write", "boot_ab", ""),
    ("S8-5", "L55-59", "write", "misc", "whole-package only; consequences unreviewed"),
    ("S9", "L60", "set-active", "a", "only inside this flow, once"),
    ("S10", "L61", "reboot", "-", "only after all prior steps succeeded and log is on disk"),
]

REFUSED_ARGS = ("--execute", "--run", "--apply", "--force", "--yes", "execute", "run", "apply")


def main(argv):
    # Hard refusal first: before printing the plan, before anything else.
    if EXECUTION_HARD_CLOSED and argv:
        for arg in argv:
            if arg in REFUSED_ARGS or arg != "--dry-run":
                print("REFUSED: execution is hard closed in this draft; no device command exists here.")
                return 3
    print("DRY RUN ONLY - no device contact, not even read-only queries.")
    print("Gates (all required before any future reviewed version; any missing gate refuses):")
    for gate_id, text in GATES:
        print(" ", gate_id, text)
    print("Plan table (audited order; unresolved stays unresolved):")
    for step, lines, category, target, note in PLAN:
        print(" ", step, lines, category, target, note)
    print("Never: lock of any form, anti bypass of any form, retry after failure,")
    print("single-partition top-ups, PATH tool names, unpinned device, on-site plan edits.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
