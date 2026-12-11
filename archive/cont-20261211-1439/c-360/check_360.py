#!/usr/bin/env python3
"""Offline classifier for saved GitHub issue #360 JSON. No network, no writes
except stdout. Never prints comment bodies (bodies are read by a human/agent
separately); prints only counts, ids, logins, timestamps, associations."""
import json, sys

MAINT = {"OWNER", "MEMBER", "COLLABORATOR"}

def classify(issue, comments):
    out = []
    if not isinstance(issue, dict) or "comments" not in issue:
        return ["VERDICT UNVERIFIED issue_json_missing_comments_count"]
    n = issue["comments"]
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        return ["VERDICT UNVERIFIED comments_count_not_nonneg_int"]
    if not isinstance(comments, list):
        return ["VERDICT UNVERIFIED comments_json_not_list"]
    poster = (issue.get("user") or {}).get("login")
    out.append(f"state={issue.get('state')} comments_count={n} "
               f"comments_fetched={len(comments)} updated_at={issue.get('updated_at')} "
               f"labels={[l.get('name') for l in issue.get('labels') or []]}")
    if len(comments) != n:
        out.append("VERDICT UNVERIFIED count_ne_fetched_paginate_or_refetch")
        return out
    if not poster:
        out.append("VERDICT UNVERIFIED poster_login_missing")
        return out
    others = maint = unknown_role = 0
    for c in comments:
        login = (c.get("user") or {}).get("login")
        assoc = c.get("author_association")
        kind = "poster" if login == poster else "non_poster"
        if kind == "non_poster":
            others += 1
            if assoc in MAINT: maint += 1
            else: unknown_role += 1
        out.append(f"comment id={c.get('id')} login={login} assoc={assoc} "
                   f"created_at={c.get('created_at')} kind={kind} "
                   f"body_chars={len(c.get('body') or '')}")
    if n == 0:
        out.append("VERDICT ZERO_COMMENTS_VERIFIED_BY_COUNT_AND_EMPTY_LIST")
    elif maint:
        out.append(f"VERDICT MAINTAINER_ASSOCIATION_REPLY_PRESENT maint={maint} "
                   f"non_poster={others} read_bodies_then_map_to_questions")
    elif others:
        out.append(f"VERDICT NON_POSTER_REPLY_ROLE_UNVERIFIED non_poster={others} "
                   f"unknown_role={unknown_role} do_not_call_it_maintainer_answer")
    else:
        out.append("VERDICT ONLY_POSTER_COMMENTS no_external_reply")
    return out

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: check_360.py issue.json comments.json"); sys.exit(2)
    with open(sys.argv[1]) as f: issue = json.load(f)
    with open(sys.argv[2]) as f: comments = json.load(f)
    print("\n".join(classify(issue, comments)))
