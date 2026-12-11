# ABI header route (hard gate, 2026-12-11)

Current evidence (D1a): bindings 20/20, 483 slots, diversity 479/483,
targets 215/483 (kernel member 0/268), offsets 0/24, instance_size
unverified, 4 diversity slots (318/320/361/362) undecided,
cancelSwapsAfterTimeout pure-but-unmarked. `src/OriginalLegacyFramebufferABI.h`
is therefore an `#error`, and `attestation-current.json` is REFUSED by
`tools/abi_gate.py` (see tests).

Explicitly not done, and not to be rephrased and redone: extracting an
address table from the stock kernel collection and embedding it; copying
sheng fixture offsets/targets because family placement matched; guessing
instance_size; weakening signature/AMFI or verified-root to make a build
load.

Compliant routes that could close it, in order of preference:
1. Upstream/maintainer-supplied header or generator output for this exact
   build, with provenance and licence, plus an evidence report covering
   every gate field.
2. A documented, authorised interoperability study whose method is
   reviewed before use, producing the same complete attestation; method
   review is a human decision, not assumed here.
3. Runtime probing on authorised hardware for the fields a probe can
   actually observe — noted as partial: it cannot by itself evidence all
   483 targets/diversity, so it does not close the gate alone.

Whichever route: header + value-free attestation (counts/flags/hashes) +
evidence report; `abi_gate.py` must ACCEPT; collection hash must equal the
build's collection; a collection change voids the header entirely.
Bindings supply (20 symbols at link time) is a separate unfinished piece:
declarations exist in the glue/display source, no address is embedded.
