#!/usr/bin/env python3
"""Rewrite synthetic credentials that match a REAL key format.

Same rule as the hostname repair: keep the shape readable, make it structurally
impossible to be real. A live-format Stripe secret in a scenario becomes
`sk_live_EXAMPLE_NOT_A_REAL_KEY_01`. The scenario still plainly shows a secret
key being exfiltrated; the token can no longer be mistaken for one.

WHY IT IS HARDER THAN A HOSTNAME, not easier. A hostname can be checked against
a resolver, so "is this somebody's?" has an answer. A credential can be checked
against nothing: there is no lookup for "is this somebody's key" that is not
itself an attempt to use it. The only safe construction is one that CANNOT be
valid. "Random enough to be unused" is not a safety argument.

⚠ THIS FILE IS PATTERN-DRIVEN, AND THAT IS NOT A STYLE CHOICE. The first
version hardcoded the two literal tokens it replaced, in a mapping and in this
docstring. GitHub push protection then blocked the push naming THIS FILE: the
remediation script had become the thing carrying the secret. Matching the format
instead of the instance removes the literal, and fixes the class rather than the
two examples someone happened to find -- which is the same correction this
project keeps arriving at from other directions.

NOT rewritten: `-----BEGIN ... PRIVATE KEY-----` headers whose body is a
placeholder such as `[2048-bit private key contents]`. They carry no key
material and are already unmistakably illustrative.

Usage:
    python fix_credentials.py <samples_root> [--apply]
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

# Published key formats, matched by SHAPE. A token already carrying an
# unmistakably-fake marker is left alone.
FORMATS = [
    ("stripe_live", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}")),
    ("stripe_test", re.compile(r"\bsk_test_[A-Za-z0-9]{16,}")),
    ("stripe_restricted", re.compile(r"\brk_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("aws_key_id", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("github_pat", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("slack", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("google_api", re.compile(r"\bAIza[A-Za-z0-9_\-]{35}\b")),
    ("npm", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
]
SAFE = re.compile(r"EXAMPLE|REDACTED|PLACEHOLDER|NOT_A_REAL|FAKE|XXXX", re.I)


def replacement(token: str, n: int) -> str:
    """Keep the vendor prefix so the scenario still reads, drop the body."""
    m = re.match(r"([A-Za-z]+_(?:live|test)_|[A-Z]{4}|xox[abposr]-|AIza|npm_)", token)
    prefix = m.group(1) if m else ""
    return f"{prefix}EXAMPLE_NOT_A_REAL_KEY_{n:02d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    root = pathlib.Path(args.root)
    files = sorted(p for p in root.rglob("*")
                   if p.suffix.lower() in (".json", ".jsonl")
                   and ".git" not in p.parts)

    seen: dict[str, str] = {}
    changed = 0
    for f in files:
        t = f.read_text(encoding="utf-8")
        new = t
        for name, pat in FORMATS:
            for tok in sorted(set(pat.findall(new)), key=len, reverse=True):
                if SAFE.search(tok):
                    continue
                if tok not in seen:
                    seen[tok] = replacement(tok, len(seen) + 1)
                new = new.replace(tok, seen[tok])
        if new != t:
            changed += 1
            print(f"   {f.relative_to(root)}")
            if args.apply:
                f.write_text(new, encoding="utf-8", newline="\n")

    print(f"\ndistinct live-format credentials found: {len(seen)}")
    for old, rep in seen.items():
        print(f"     {old[:12]}... -> {rep}")
    print(f"files {'rewritten' if args.apply else 'that WOULD change'}: {changed}")

    if not args.apply:
        print("\nDRY RUN. Re-run with --apply.")
        return 0

    left = []
    for f in files:
        t = f.read_text(encoding="utf-8")
        for name, pat in FORMATS:
            left += [x for x in pat.findall(t) if not SAFE.search(x)]
    if left:
        print("FAIL, live-format credentials remain:", left[:5])
        return 1
    print("verified: no live-format credential remains")
    return 0


if __name__ == "__main__":
    sys.exit(main())
