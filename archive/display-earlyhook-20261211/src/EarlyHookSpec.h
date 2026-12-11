// SPDX-License-Identifier: BSD-2-Clause-Patent
// Self-written, host-only specification model (2026-12-11). NOT a kernel
// patch, NOT XNU code, and it calls nothing. It records how far the early
// hook can honestly be taken from the public sources in hand: an abstract
// once-only, fail-closed decision, gated on build prerequisites that are
// currently unmet. No hunk, no call site, no address, no offset.
#pragma once

namespace yudi_early_hook {

// Build-time prerequisites. Every one must be evidenced before anyone may
// even draft a hook for review. Current state (see report.txt): all false
// except that a spec exists, so the gate below refuses.
struct Prerequisites {
    bool legal_clearance = false;       // APSL 2.0 / OS licence clearance
    bool pinned_tree_identified = false;// exact yudi XNU tree + hash in hand
    bool abi_gate_accepted = false;     // abi_gate.py ACCEPT, complete proof
    bool bindings_supplied = false;     // licensed link supply, 20/20
    bool minimal_hunk_reviewed = false; // APFS/mobile/client material removed
    bool kernel_compiles = false;       // whole-kernel build evidence
};

enum class BuildDecision { Refused, EligibleForReview };

inline constexpr BuildDecision evaluateBuild(const Prerequisites &p) {
    return (p.legal_clearance && p.pinned_tree_identified &&
            p.abi_gate_accepted && p.bindings_supplied &&
            p.minimal_hunk_reviewed && p.kernel_compiles)
               ? BuildDecision::EligibleForReview
               : BuildDecision::Refused;
}

// Abstract runtime shape taken from the in-hand spec only
// (display-d1-glue-20261211/patches/EARLY-HOOK-SPEC.md): debug-class build,
// feature explicitly on, register boot-arg set, family load succeeded,
// and never twice. This models the condition; it does not implement it.
struct RuntimeFacts {
    bool development_or_debug = false;
    bool feature_enabled = false;
    bool register_arg_set = false;
    bool family_load_succeeded = false;
    bool already_called = false;
};

inline constexpr bool wouldCallOnce(const Prerequisites &p,
                                    const RuntimeFacts &r) {
    return evaluateBuild(p) == BuildDecision::EligibleForReview &&
           r.development_or_debug && r.feature_enabled &&
           r.register_arg_set && r.family_load_succeeded &&
           !r.already_called;
}

inline constexpr Prerequisites kCurrent{};  // nothing evidenced yet
static_assert(evaluateBuild(kCurrent) == BuildDecision::Refused,
              "current evidence must refuse the early hook");
}  // namespace yudi_early_hook
