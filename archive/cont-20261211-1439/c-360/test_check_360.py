#!/usr/bin/env python3
# Synthetic fixtures only; no real logins, bodies, or identifiers.
from check_360 import classify
def iss(n): return {"comments": n, "state": "open", "updated_at": "T",
                    "labels": [], "user": {"login": "poster-x"}}
def com(i, login, assoc): return {"id": i, "user": {"login": login},
    "author_association": assoc, "created_at": "T", "body": "synthetic"}
cases = [
 ("zero", iss(0), [], "ZERO_COMMENTS_VERIFIED"),
 ("missing-count", {"state": "open"}, [], "UNVERIFIED"),
 ("count-mismatch", iss(2), [com(1, "other-x", "MEMBER")], "count_ne_fetched"),
 ("maintainer", iss(1), [com(1, "other-x", "MEMBER")], "MAINTAINER_ASSOCIATION"),
 ("role-unknown", iss(1), [com(1, "other-x", "NONE")], "ROLE_UNVERIFIED"),
 ("only-poster", iss(1), [com(1, "poster-x", "NONE")], "ONLY_POSTER"),
 ("bad-count", iss(-1), [], "UNVERIFIED"),
 ("bool-count", iss(True), [], "UNVERIFIED"),
]
ok = 0
for name, i, c, want in cases:
    got = "\n".join(classify(i, c))
    assert want in got, (name, got)
    assert "synthetic" not in got, (name, "body leaked into summary")
    ok += 1; print(f"PASS {name}")
print(f"{ok}/{len(cases)}")
