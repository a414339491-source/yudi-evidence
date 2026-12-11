#include "../src/EarlyHookSpec.h"
#include <cstdio>
int main() {
    int n = 0, f = 0;
    auto ck = [&](bool c) { n++; if (!c) f++; };
    using namespace yudi_early_hook;
    Prerequisites all{true, true, true, true, true, true};
    RuntimeFacts ok{true, true, true, true, false};
    ck(evaluateBuild(kCurrent) == BuildDecision::Refused);
    ck(evaluateBuild(all) == BuildDecision::EligibleForReview);
    ck(wouldCallOnce(all, ok));
    ck(!wouldCallOnce(kCurrent, ok));            // runtime never overrides gate
    // each prerequisite alone missing refuses
    for (int i = 0; i < 6; i++) {
        Prerequisites p = all;
        bool *fields[6] = {&p.legal_clearance, &p.pinned_tree_identified,
                           &p.abi_gate_accepted, &p.bindings_supplied,
                           &p.minimal_hunk_reviewed, &p.kernel_compiles};
        *fields[i] = false;
        ck(evaluateBuild(p) == BuildDecision::Refused);
        ck(!wouldCallOnce(p, ok));
    }
    RuntimeFacts r;
    r = ok; r.development_or_debug = false; ck(!wouldCallOnce(all, r));
    r = ok; r.feature_enabled = false;      ck(!wouldCallOnce(all, r));
    r = ok; r.register_arg_set = false;     ck(!wouldCallOnce(all, r));
    r = ok; r.family_load_succeeded = false;ck(!wouldCallOnce(all, r));
    r = ok; r.already_called = true;        ck(!wouldCallOnce(all, r));
    ck(!wouldCallOnce(all, RuntimeFacts{}));
    std::printf("early-hook spec host tests %d/%d\n", n - f, n);
    return f ? 1 : 0;
}
