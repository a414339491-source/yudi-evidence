# Early hook — SPEC ONLY, not a patch (unfinished piece 24/27)

Audited upstream (UniXNU core, BSD-2-Clause-Patent,
patches/xnu/offline-component-load-probes.patch): under DEVELOPMENT||DEBUG,
after `OSKextLoadKextWithIdentifier("com.apple.iokit.IOMobileGraphicsFamily")`
succeeds and `offline-legacy-register` is set, XNU calls
`native_legacy_display_probe()`. That upstream patch also carries APFS,
mobile-display and client-probe material that is out of D1 scope, and this
round has no pinned yudi XNU tree in hand to cut/test a minimal hunk
against. No hunk is fabricated here.

Acceptance for the real piece: minimal hunk against the pinned yudi XNU
tree; DEVELOPMENT||DEBUG + XNU_NATIVE_LEGACY_DISPLAY gated; family-load
failure or missing boot-arg = no call; exactly one call site; applies
cleanly and the resulting kernel compiles. Until then: NOT DONE.
