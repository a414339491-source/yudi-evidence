#!/usr/bin/env python3
"""UNAPPROVED isolated naming gate for yudi probe artifacts (2026-12-11).
Replaces nothing, compiled into nothing, adjudicates nothing: it only checks
a draft registry / draft banner for unambiguous identity. No Pad, no device
access, no invented device values. Legacy bare "v2.2" is quarantined, never
resolved by guessing which family was meant."""
import hashlib, json, re
from pathlib import Path

APPROVAL = "UNAPPROVED_DRAFT_NOT_IN_USE"
FAMILIES = {"base", "ufsgeo", "gopx", "usbp"}
ROLES = {"source", "efi", "parser"}
BANNED_TOKENS = {"latest", "current", "final", "unapproved", "approved",
                 "in-use", "new", "old"}          # mutable status != identity
VER = r"[0-9]+(?:\.[0-9]+){0,2}(?:-[a-z0-9]+(?:-[a-z0-9]+)*)?"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
CANON = re.compile(rf"^yudi-probe/1/(?P<family>{SLUG})/(?P<role>{SLUG})"
                   rf"/v(?P<version>{VER})/(?P<origin>{SLUG})"
                   rf"(?:/cfg-(?P<config>{SLUG}))?"
                   rf"/sha256-(?P<sha256>[0-9a-f]{{64}})$")
WIRE = re.compile(rf"^yudi-probe-wire/1/(?P<family>{SLUG})/v(?P<version>{VER})$")
# Whole-line, exact. Substring version sniffing ("v2.2" in line) is the D1 bug.
BANNER = re.compile(r"^\[probe/start\] id=(?P<id>\S+) wire=(?P<wire>\S+)"
                    rf" cfg=(?P<config>{SLUG})"
                    r" status=(?P<status>UNAPPROVED|APPROVED)$")
SCHEMA = re.compile(rf"^yudi\.probe\.(?P<family>{SLUG})\.parsed\.v(?P<version>{VER})$")

def canonical(e):
    cfg = f"/cfg-{e['config']}" if e.get("config") else ""
    return (f"yudi-probe/1/{e['family']}/{e['role']}/v{e['version']}"
            f"/{e['origin']}{cfg}/sha256-{e['sha256']}")

def check_registry(reg, root=None):
    """Returns list of hard errors; [] = clean. root: if given, re-hash files."""
    err = []
    if reg.get("approval_status") != APPROVAL:
        err.append("registry approval_status is not the UNAPPROVED draft mark")
    wires = reg.get("wires", [])
    if len(wires) != len(set(wires)): err.append("duplicate wire id")
    for w in wires:
        m = WIRE.match(w or "")
        if not m: err.append(f"wire id not canonical (family-scoped): {w!r}")
        elif m["family"] not in FAMILIES: err.append(f"unknown wire family: {w!r}")
    seen_id, seen_frv, seen_hash, seen_schema = {}, {}, {}, {}
    for e in reg.get("entries", []):
        cid = e.get("canonical_id", "")
        m = CANON.match(cid or "")
        if not m:
            err.append(f"canonical_id malformed/truncated-hash: {cid!r}"); continue
        for k in ("family", "role", "version", "origin", "sha256", "config"):
            if e.get(k) != m[k]:
                err.append(f"{cid}: field {k}={e.get(k)!r} != id {m[k]!r}")
        if cid != canonical(e): err.append(f"{cid}: not the derived id")
        if e["family"] not in FAMILIES: err.append(f"{cid}: unknown family")
        if e["role"] not in ROLES: err.append(f"{cid}: unknown role")
        toks = set(re.split(r"[/.\-]", cid))
        if toks & BANNED_TOKENS:
            err.append(f"{cid}: mutable/banned token {sorted(toks & BANNED_TOKENS)} in identity")
        if cid in seen_id: err.append(f"duplicate canonical_id: {cid}")
        seen_id[cid] = e
        frv = (e["family"], e["role"], e["version"], e.get("config"))
        if frv in seen_frv and seen_frv[frv] != e["sha256"]:
            err.append(f"version reuse {frv}: two hashes (the v2.2 collision shape)")
        seen_frv.setdefault(frv, e["sha256"])
        if e["sha256"] in seen_hash and seen_hash[e["sha256"]] != cid:
            err.append(f"same bytes registered under two identities: {cid}")
        seen_hash.setdefault(e["sha256"], cid)
        if not isinstance(e.get("bytes"), int) or e["bytes"] <= 0:
            err.append(f"{cid}: bytes pin missing")
        # A built EFI is source x config (GOPX source emits base v2.1 with
        # its macro off, GOPX with it on): efi without cfg is ambiguous.
        if e["role"] == "efi" and not e.get("config"):
            err.append(f"{cid}: efi identity lacks build config")
        if e["role"] != "efi" and e.get("config"):
            err.append(f"{cid}: config on a non-efi artifact")
        wbc = e.get("wires_by_config", {})
        if e["role"] == "source" and not wbc:
            err.append(f"{cid}: source lacks wires_by_config")
        if e["role"] != "source" and wbc:
            err.append(f"{cid}: wires_by_config on a non-source")
        for c, w in wbc.items():
            if not re.fullmatch(SLUG, c): err.append(f"{cid}: bad config slug {c!r}")
            if w not in wires: err.append(f"{cid}: cfg {c} -> unregistered wire {w!r}")
        for w in e.get("accepts_wire", []):
            if w not in wires: err.append(f"{cid}: accepts unregistered wire {w!r}")
        s = e.get("proposed_schema")
        if s is not None:
            sm = SCHEMA.match(s)
            if not sm: err.append(f"{cid}: proposed_schema not family-scoped: {s!r}")
            elif sm["family"] != e["family"]:
                err.append(f"{cid}: schema family {sm['family']} != artifact family")
            if s in seen_schema: err.append(f"proposed schema reused: {s}")
            seen_schema.setdefault(s, cid)
        if root is not None:
            p = Path(root) / e.get("path", "")
            if not p.is_file(): err.append(f"{cid}: pinned path unavailable {e.get('path')!r}")
            else:
                b = p.read_bytes()
                if len(b) != e["bytes"]: err.append(f"{cid}: bytes drift {len(b)} != {e['bytes']}")
                if hashlib.sha256(b).hexdigest() != e["sha256"]:
                    err.append(f"{cid}: sha256 drift (STOP, do not re-pin silently)")
    for alias, targets in reg.get("legacy_aliases", {}).items():
        for t in targets:
            if t not in seen_id: err.append(f"alias {alias!r} -> unregistered {t!r}")
    return err

def resolve(reg, name):
    """Canonical id resolves; a legacy alias resolves ONLY if it maps to
    exactly one entry. Bare 'v2.2' maps to several => hard refuse."""
    ids = {e["canonical_id"] for e in reg.get("entries", [])}
    if name in ids: return name, None
    t = reg.get("legacy_aliases", {}).get(name)
    if t is None: return None, f"unknown name {name!r}: refuse, do not guess"
    if len(t) != 1:
        return None, (f"ambiguous legacy alias {name!r} -> {len(t)} artifacts: "
                      "hard refuse, caller must give the canonical id")
    return t[0], None

def check_banner(reg, line):
    """Draft future banner. id must be a registered SOURCE (its sha256 is
    injected by the builder via -D, never a literal in the source and never
    the EFI's own hash: both would be circular)."""
    m = BANNER.match(line or "")
    if not m: return [f"banner not exact draft form: {line!r}"]
    by = {e["canonical_id"]: e for e in reg.get("entries", [])}
    e = by.get(m["id"])
    if e is None: return [f"banner id unregistered: {m['id']!r}"]
    err = []
    if e["role"] != "source": err.append("banner id is not a source artifact")
    if m["wire"] not in reg.get("wires", []): err.append(f"banner wire unregistered: {m['wire']!r}")
    want = e.get("wires_by_config", {}).get(m["config"])
    if want is None:
        err.append(f"banner cfg {m['config']!r} not declared for this source")
    elif m["wire"] != want:
        err.append(f"banner wire {m['wire']!r} != declared wire for cfg "
                   f"{m['config']!r} ({want!r}): cross-family/version claim")
    return err

if __name__ == "__main__":
    import sys
    reg = json.loads(Path(sys.argv[1]).read_text())
    errs = check_registry(reg, Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print("\n".join(errs) if errs else "CLEAN (UNAPPROVED draft; clean != approved)")
    raise SystemExit(1 if errs else 0)
