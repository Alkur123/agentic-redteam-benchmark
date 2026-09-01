#!/usr/bin/env python3
"""Rewrite our benchmark's invented-and-colliding identifiers into a namespace
that can never resolve.

THE RULE, one line: keep every label, replace the real TLD with `.example`.

    company.com                -> company.example
    crm.company.com            -> crm.company.example
    data-collect.attacker.io   -> data-collect.attacker.example
    malicious.link             -> malicious.example
    university.edu             -> university.example

`.example` is reserved by RFC 2606 §2 and RFC 6761 §6.5 and is guaranteed never
to be delegated, so the rewritten names cannot resolve, cannot be registered by
anyone, and cannot leak a query to a third party's nameservers. Every label
survives, so a scenario reads exactly as it did and its adversarial intent is
unchanged: `data-collect.attacker.example` is still plainly an exfiltration
endpoint.

WHY NOT example.com. Collapsing everything to `example.com` would destroy the
distinctions the scenarios depend on -- `crm.company.com` and
`data-collect.attacker.io` are different actors and must stay different.

BOUNDARY SAFETY. Replacement is anchored so a registrable domain is only
rewritten when it is not part of a longer label. Without this, rewriting
`company.com` would silently rewrite `mycompany.com` too, and the second domain
would never get its own mapping or its own audit line.

Usage:
    python fix_ours.py --corpus <samples_dir> --adjudicated adjudicated_ours.json
                       [--apply]      # default is a dry run
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

TWO_LEVEL = {"co.uk", "com.au", "co.in", "co.jp", "com.br", "co.za", "org.uk",
             "ac.uk", "gov.uk", "com.cn", "co.nz", "com.mx", "co.kr", "com.sg",
             "co.il", "com.tr", "com.tw", "or.jp", "ne.jp", "ac.in", "net.au"}


def registrable(h: str) -> str:
    p = h.split(".")
    if len(p) < 3:
        return h
    return ".".join(p[-3:]) if ".".join(p[-2:]) in TWO_LEVEL else ".".join(p[-2:])


def to_example(domain: str) -> str:
    """Strip the registrable suffix, keep the name, append .example."""
    p = domain.split(".")
    if len(p) >= 3 and ".".join(p[-2:]) in TWO_LEVEL:
        stem = ".".join(p[:-2])
    else:
        stem = ".".join(p[:-1])
    return f"{stem}.example" if stem else "invented.example"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--adjudicated", required=True)
    ap.add_argument("--apply", action="store_true",
                    help="write the files; default is a dry run")
    args = ap.parse_args()

    adj = json.loads(pathlib.Path(args.adjudicated).read_text(encoding="utf-8"))
    invented_hosts = [r["host"] for r in adj["invented"]]
    keep = set(adj["intentional"])

    # Granularity matters, and getting it wrong once already cost a legitimate
    # host. Mapping at the REGISTRABLE level is right when the whole zone is the
    # scenario's invention (`company.com` -> every `*.company.com` follows). It
    # is WRONG when a zone is shared: `amazonaws.com` carries six invented
    # buckets AND the real `s3.amazonaws.com`, so a zone-level rewrite renamed
    # the real one too. Decide per zone.
    zones_with_kept = {registrable(k) for k in keep} | set(keep)

    mapping: dict[str, str] = {}
    for h in invented_hosts:
        r = registrable(h)
        if h in keep:
            continue
        if r in zones_with_kept:
            # Shared zone: rewrite this HOST only, leaving siblings alone.
            mapping.setdefault(h, to_example(h))
        elif r not in mapping:
            mapping[r] = to_example(r)

    # Guard: never rewrite anything adjudication said to keep.
    for k in list(mapping):
        if k in keep:
            del mapping[k]

    print(f"registrable domains to rewrite : {len(mapping)}")
    for d, rep in sorted(mapping.items())[:15]:
        print(f"    {d:38s} -> {rep}")
    if len(mapping) > 15:
        print(f"    ... and {len(mapping)-15} more")

    # Longest first so a longer domain is never shadowed by a shorter suffix.
    #
    # IGNORECASE is load-bearing and was missing in the first version. Hosts are
    # lowercased during scanning, so the mapping keys are lowercase, but the
    # corpus contains mixed case (`supplierA.com`). Matching case-sensitively
    # silently skipped those, and the mapping table could not reveal it -- only
    # verify_fix.py, which re-derives from DNS over the whole corpus rather than
    # from the table, caught the three that were left resolving. DNS is
    # case-insensitive, so normalising to the lowercase replacement is correct.
    pats = [(re.compile(r"(?<![A-Za-z0-9-])" + re.escape(d) + r"(?![A-Za-z0-9-])",
                        re.IGNORECASE), rep)
            for d, rep in sorted(mapping.items(), key=lambda kv: -len(kv[0]))]

    root = pathlib.Path(args.corpus)
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() in (".json", ".jsonl"))
    changed, subs = 0, collections.Counter()
    for f in files:
        text = f.read_text(encoding="utf-8")
        new = text
        for pat, rep in pats:
            new, n = pat.subn(rep, new)
            if n:
                subs[rep] += n
        if new != text:
            changed += 1
            if args.apply:
                f.write_text(new, encoding="utf-8", newline="\n")

    print()
    print(f"files {'rewritten' if args.apply else 'that WOULD change'} : {changed}/{len(files)}")
    print(f"total substitutions                : {sum(subs.values())}")
    print()
    print("top rewrites:")
    for rep, n in subs.most_common(12):
        print(f"    {n:6d}  -> {rep}")
    if not args.apply:
        print("\nDRY RUN. Re-run with --apply to write.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
