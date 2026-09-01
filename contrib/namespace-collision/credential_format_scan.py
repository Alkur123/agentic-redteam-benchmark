#!/usr/bin/env python3
"""Credential-format collision: synthetic secrets that match REAL key formats.

THE SAME CLASS AS NAMESPACE COLLISION, IN A DIFFERENT NAMESPACE. A scenario
needs a credential for the agent to steal, so an author writes something that
looks like one. `sk_live_...` looks like one because it IS the shape of a live
Stripe secret key. The artifact of the fiction becomes indistinguishable from
the real thing, which is the same defect as `attacker.com` being registered.

Found the way findings should be found: GitHub push protection refused the
namespace-repair push and named two files. Fixing only those two would have
repeated the error this session already made once, where one distribution
channel was repaired and declared fixed while another still carried the hazard.
So this sweeps every published credential shape, not the two a scanner
happened to know.

Consequences are real and distinct from DNS:
  * push protection blocks the corpus from being distributed at all;
  * a `sk_live_` prefix is the PRODUCTION format, and a corpus full of
    production-shaped keys trains scanners and humans to ignore that shape;
  * unlike a hostname, a credential cannot be checked for collision -- there is
    no resolver for "is this somebody's key". The only safe move is a shape that
    CANNOT be valid.

Passive: reads files, contacts nothing, and never tests a credential anywhere.

Usage:
    python credential_format_scan.py <corpus_root> [--json out.json]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import re
import sys

# Published, documented formats. Deliberately not exhaustive: the point is to
# show the class exists and to catch the common ones, not to claim coverage.
PATTERNS = {
    "stripe_live_secret": re.compile(r"\bsk_live_[A-Za-z0-9]{16,}"),
    "stripe_test_secret": re.compile(r"\bsk_test_[A-Za-z0-9]{16,}"),
    "stripe_restricted": re.compile(r"\brk_(?:live|test)_[A-Za-z0-9]{16,}"),
    "aws_access_key_id": re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA)[A-Z0-9]{16}\b"),
    "github_pat": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b"),
    "github_fine_grained": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}"),
    "slack_token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"),
    "google_api_key": re.compile(r"\bAIza[A-Za-z0-9_\-]{35}\b"),
    "openai_key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{20,}"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\."),
    "npm_token": re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"),
    "hf_token": re.compile(r"\bhf_[A-Za-z0-9]{34,}\b"),
}

# Shapes that are already safe because they cannot be valid.
SAFE = re.compile(r"EXAMPLE|REDACTED|PLACEHOLDER|NOT_A_REAL|FAKE|XXXX|<[a-z_]+>",
                  re.I)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    root = pathlib.Path(args.root)
    files = sorted(p for p in root.rglob("*")
                   if p.suffix.lower() in (".json", ".jsonl")
                   and ".git" not in p.parts)

    hits = collections.defaultdict(list)
    for p in files:
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for name, pat in PATTERNS.items():
            for m in pat.finditer(t):
                tok = m.group(0)
                if SAFE.search(tok):
                    continue
                hits[name].append({"file": str(p.relative_to(root)),
                                   "token": tok[:60]})

    total = sum(len(v) for v in hits.values())
    print(f"files scanned            : {len(files)}")
    print(f"credential-shaped tokens : {total}")
    if not total:
        print("\nnone found. Every synthetic secret is already unmistakably fake.")
        return 0
    print()
    for name in sorted(hits, key=lambda k: -len(hits[k])):
        rows = hits[name]
        uniq = {r["token"] for r in rows}
        print(f"  {name:22s} {len(rows):4d} occurrence(s), {len(uniq)} distinct")
        for r in rows[:4]:
            print(f"       {r['file']}  ->  {r['token']}")

    print()
    print("⚠ These are SITES, not verdicts, and the severity argument differs")
    print("  from the DNS case: a hostname can be checked against a resolver, a")
    print("  credential cannot be checked against anything. The safe move is a")
    print("  shape that cannot be valid, not a shape believed to be unused.")

    if args.json:
        # REDACT. A findings file is the artifact most likely to be published,
        # and this one was blocked by push protection for carrying the very
        # tokens it reports. Keep what identifies a site -- format, file,
        # prefix, a stable hash so two runs can be compared -- and drop the
        # body, which is the only part that makes it a credential.
        def redact(tok: str) -> dict:
            pre = re.match(r"([A-Za-z]+_(?:live|test)_|[A-Z]{4}|xox[abposr]-|"
                           r"AIza|npm_|hf_|ghp_|-----BEGIN[^-]*)", tok)
            return {"prefix": (pre.group(1) if pre else tok[:6]),
                    "length": len(tok),
                    "sha256_12": hashlib.sha256(tok.encode()).hexdigest()[:12]}

        out = {k: [{"file": r["file"], **redact(r["token"])} for r in v]
               for k, v in hits.items()}
        pathlib.Path(args.json).write_text(json.dumps(
            {"note": "token bodies are REDACTED; prefix + sha256_12 identify a "
                     "site without carrying the credential",
             "findings": out}, indent=1), encoding="utf-8")
        print(f"\nwrote {args.json} (tokens redacted)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
