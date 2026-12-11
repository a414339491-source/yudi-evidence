"""yudi UFS power/handover producer->consumer sequences, 2026-12-11.

OFFLINE design data only. No MMIO, no register values, no programming
sequence contents, no guessed parameters. Step names describe WHO must
produce WHAT evidence before WHOM may consume it; every hardware step
is a future, separately reviewed/approved unit that does not exist.
DO NOT BOOT. Storage 0/6, formal pair 0/2, flashable 0/1.

Actors:
  REVIEW   recorded Dot/Tom review decision (not the implementer)
  PLATFORM platform services (regulators/ICC/reset GPIO/RPMh, IRQ,
           allocation) -- never silently added MMIO windows
  OWNER    the single apps-SMMU owner (placement still unadjudicated)
  GATES    in-record pure logic (power proof / handover / hw gate)
  HW       missing SM8475 UFS hardware unit
  PROBE    scheme-1-only bounded probe unit, run by/for OWNER
  ADAPTER  read-only adapter + window sources (in record, isolated)
  CONSUMER authenticated-window reader; never whole-device

A step is (id, producer, consumer, requires, note). `requires` are
evidence ids produced by earlier steps. The checker in check.py proves
ordering/invariants over THIS data; it proves no hardware.
"""

# Common evidence prefix. Power mode is a branch, not a step choice the
# implementer may make: STRICT_AS_WORDED has no v1 producer for direct
# TCU/TBU status (out of window, semantics unproven) and therefore
# terminates in refusal; only a recorded review rescope opens v1.
STRICT_TERMINAL = [
    ("review_mode", "REVIEW", "GATES", (),
     "STRICT_AS_WORDED kept: direct TCU/TBU status required"),
    ("tcu_direct_status", "NOBODY_V1", "GATES", (),
     "no in-window producer, semantics unproven: v1 refusal, stop"),
]

def _prefix(static_producer, static_consumer):
    return [
        ("review_rescope", "REVIEW", "GATES", (),
         "recorded V1_RESCOPED decision; implementer/owner cannot self-approve"),
        ("static_description", static_producer, static_consumer, (),
         "five windows+SID/SPI/banks/groups presence/coherence only; "
         "live handover is NOT a board-description fact"),
        ("owner_claim", "OWNER", "GATES", ("static_description",),
         "single SMMU owner serialises all clients; UFS is not global owner"),
        ("access_safety", "PLATFORM", "OWNER", ("owner_claim",),
         "recoverable sync abort/SError in this context OR owner attestation; "
         "before the first MMIO read"),
        ("idr_stable", "OWNER", "GATES", ("access_safety",),
         "IDR0/IDR1 two live reads, decoded coherent; mismatch vs 78/120 stops"),
        ("snapshot_stable", "OWNER", "GATES", ("idr_stable",),
         "full SMR/S2CR two live reads identical; decode rules versioned first"),
        ("owner_holds_state", "OWNER", "GATES", ("owner_claim", "snapshot_stable"),
         "no clock/power gating transition snapshot..DMA probe"),
        ("clocks_power_on", "GATES", "GATES",
         ("review_rescope", "access_safety", "idr_stable",
          "snapshot_stable", "owner_holds_state"),
         "rescoped flag only: config path powered+held; translation unproven here"),
        ("proofs_rest", "PLATFORM", "GATES", ("owner_claim",),
         "S2CR write behaviour, others preserved, UFS DMA quiesced, own "
         "least-privilege tables+buffers, fault IRQ routed, TLB sync known; "
         "each its own evidence, none from DT/Android/inference"),
        ("plan", "GATES", "OWNER",
         ("clocks_power_on", "proofs_rest", "snapshot_stable"),
         "8 proofs -> PLAN_NEW_GROUP/PLAN_REPROGRAM or REFUSE; never proven"),
        ("program_smmu", "OWNER", "OWNER", ("plan",),
         "future reviewed unit; new CB+own tables, no inheritance/global reset"),
        ("readback_static", "OWNER", "GATES", ("program_smmu",),
         "group exact, CB ours, others unchanged, TLB sync done"),
        ("hw_prereqs", "PLATFORM", "HW", ("static_description",),
         "PHY layout, regulators, ICC vote, clock sequence, reset line, "
         "DMA buffers, bounded timeouts: each evidenced, today mostly U"),
    ]

def _tail(bringup_producer):
    return [
        ("bringup", bringup_producer, "GATES",
         ("readback_static", "hw_prereqs"),
         "supplies/ICC..link, gap-free, stopping BEFORE the first DMA: "
         "public-order device-init may itself DMA, so the split point is "
         "first-DMA, not a stage name (unproven for yudi); no window data, "
         "no write path, nothing published"),
        ("dma_probe", bringup_producer, "GATES", ("bringup",),
         "earliest bounded DMA into own buffers only, fault-free; this, not "
         "the power flag, is the translation-path evidence"),
        ("handover_proven", "GATES", "ADAPTER",
         ("readback_static", "dma_probe"),
         "all six readback items; bound to this programming+bringup epoch"),
    ]

# Scheme 1 (in record): owner runs a bounded probe BEFORE the adapter;
# adapter gate unchanged. Honest form needs two steps the in-record
# interface does NOT have (epoch token + handle adoption): the adapter
# today consumes only a bool in the description and then calls
# hw_open_readonly itself, i.e. a second bring-up whose epoch the probe
# never proved, or a still-live host nobody handed it.
SCHEME1 = _prefix("GATES", "PROBE") + _tail("PROBE") + [
    ("epoch_token", "OWNER", "ADAPTER", ("handover_proven",),
     "MISSING INTERFACE: binds plan/CB/tables/buffers+live host handle; "
     "a bare bool carries none of it"),
    ("adopt_handle", "ADAPTER", "HW", ("epoch_token", "static_description"),
     "MISSING INTERFACE: adopt the proved live host instead of re-opening; "
     "teardown+reopen would need a fresh probe, i.e. scheme 1 again"),
    ("descriptors_capacity", "HW", "ADAPTER", ("adopt_handle",),
     "disk/capacity/LBA/transfer limit probed live, never DT/fixed values"),
    ("publish", "ADAPTER", "CONSUMER",
     ("handover_proven", "descriptors_capacity"),
     "read-only provider+limits; first publication in the chain"),
    ("window_read", "ADAPTER", "CONSUMER", ("publish",),
     "per authenticated window only; no whole-device source"),
]

# Scheme 1 as literally in record today (bool only, adapter re-opens).
# Kept so the checker can show it fails epoch binding, not as a proposal.
SCHEME1_BOOL_ONLY = _prefix("GATES", "PROBE") + _tail("PROBE") + [
    ("descriptors_capacity", "HW", "ADAPTER", ("handover_proven",),
     "adapter calls hw_open itself: second, unproved bring-up epoch"),
    ("publish", "ADAPTER", "CONSUMER",
     ("handover_proven", "descriptors_capacity"), "bool-only"),
    ("window_read", "ADAPTER", "CONSUMER", ("publish",), "bool-only"),
]

# Scheme 2 (in record): split hw_open into bring-up and publish; the
# handover gate moves to just before publish. Static description
# validation stays BEFORE any hardware call; only the live bool moves.
SCHEME2 = _prefix("ADAPTER", "HW") + _tail("HW") + [
    ("descriptors_capacity", "HW", "ADAPTER", ("handover_proven",),
     "same unit, same epoch; descriptors after proof, before publish"),
    ("publish", "ADAPTER", "CONSUMER",
     ("handover_proven", "descriptors_capacity"),
     "publish gate = handover+capacity+read-only+gap-free stages"),
    ("window_read", "ADAPTER", "CONSUMER", ("publish",),
     "per authenticated window only"),
]

# Failure rule shared by both (checked as data, executed by nobody):
FAILURE = {
    "any_step_refuses": "whole chain refuses; no partial flag/plan/provider",
    "after_program_smmu": "owner restores-or-faults own group only, others "
                          "unchanged, TLB sync; exact sequence unreviewed",
    "after_bringup": "release everything, zero outputs, DMA quiesced first",
    "dma_probe_timeout": "refuse + back to review (TCU halt is a hypothesis, "
                         "never a licence to widen windows on the spot)",
    "retry": "no in-boot retry of a different register/epoch to 'see'; "
             "a new epoch re-earns snapshot..probe in full",
}
