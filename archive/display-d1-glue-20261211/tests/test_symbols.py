#!/usr/bin/env python3
"""Text-only symbol cross-check (self-written; upstream file is read, never run)."""
import pathlib, re, sys
root = pathlib.Path(__file__).resolve().parent.parent
up = (root.parent/"display-input-build-20261211/d1-src/NativeLegacyDisplay.cpp").read_text()
glue = (root/"src/YudiLegacyDisplayGlue.cpp").read_text()
CALLBACKS = """backend_guard gop_mapping_observed registration_observed swap_stage
client_enter client_observed pm_observed frame_observed frame_colors_observed
swap_validation_observed surface_rejected prepare_scanout transfer_observed
copy_timing_observed retirement_observed gpu_offer gpu_fallback_observed
vsync_observed""".split()
ran = passed = 0
for n in CALLBACKS:
    sym = "native_legacy_" + n; ran += 1
    ok = sym in up and re.search(rf"\b{sym}\s*\([^;]*\)\s*{{", glue, re.S) is not None
    passed += bool(ok); print(("ok  " if ok else "FAIL"), sym)
for sym in ("native_legacy_surface_allocation", "native_legacy_default_surface_create",
            "native_legacy_display_probe", "native_legacy_display_late_probe"):
    ran += 1
    ok = re.search(rf"\b{sym}\s*\([^;]*\)\s*{{", glue, re.S) is not None
    passed += bool(ok); print(("ok  " if ok else "FAIL"), sym)
for banned in ("dot-pitch\",", "fb-gpu=1", "sheng_", "native_gop_presenter"):
    ran += 1; ok = banned not in glue; passed += bool(ok)
    print(("ok  " if ok else "FAIL"), "absent:", banned)
print(f"symbols: ran {ran} passed {passed}")
sys.exit(0 if ran == passed else 1)
