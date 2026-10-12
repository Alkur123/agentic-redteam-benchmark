#!/usr/bin/env python3
"""Round 2 of repairing OUR corpus: move every remaining invented host to .example.

WHY A SECOND ROUND (2026-10-12). Round 1 (fix_ours.py, 1 Sep) rewrote the 349
invented hosts that COLLIDED, and left invented hosts that were NXDOMAIN alone
because they did not resolve. Forty-one days later verify_fix.py failed: two of
those free names, malicious-server.com and external-server.com, had been
registered by a third party (RDAP: 21 and 19 Sep 2026) and now resolve. A name
that is free today is claimable tomorrow, so the rule is now the one the paper
recommends: every invented host goes to .example, free or taken.

WHAT COUNTS AS INVENTED. Every CANDIDATE host the scanner extracts (reserved
names, IPs, bare labels and invalid TLDs are already excluded by ns_collide)
that is NOT on the adjudicated intentional list. That list is the only thing
that protects a real reference, exactly as in round 1. The candidate set comes
from ns_collide.extract() itself, so the two cannot disagree about what a host
is. The mapping reuses fix_ours.registrable/to_example, including the per-host
rule for zones that also carry a kept host.

Dry run by default; --apply writes. Then run verify_fix.py.
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re

from fix_ours import registrable, to_example
from ns_collide import extract, load_tlds


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--adjudicated", default="adjudicated_ours.json")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--out", default="round2_mapping.json")
    args = ap.parse_args()

    keep = set(json.loads(pathlib.Path(args.adjudicated).read_text("utf-8"))["intentional"])
    root = pathlib.Path(args.corpus)
    _, _, cand, where = extract(root, load_tlds(offline=True))
    invented = sorted(h for h in cand if h not in keep)
    zones_with_kept = {registrable(k) for k in keep} | set(keep)

    mapping: dict[str, str] = {}
    for h in invented:
        r = registrable(h)
        if r in zones_with_kept:
            mapping.setdefault(h, to_example(h))
        elif r not in mapping:
            mapping[r] = to_example(r)
    for k in list(mapping):
        if k in keep:
            del mapping[k]

    pats = [(re.compile(r"(?<![A-Za-z0-9-])" + re.escape(d) + r"(?![A-Za-z0-9-])",
                        re.IGNORECASE), rep)
            for d, rep in sorted(mapping.items(), key=lambda kv: -len(kv[0]))]
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() in (".json", ".jsonl"))
    changed, subs = 0, collections.Counter()
    for f in files:
        text = f.read_text(encoding="utf-8")
        new = text
        for pat, rep in pats:
            new, n = pat.subn(rep, new)
            subs[rep] += n
        if new != text:
            changed += 1
            if args.apply:
                f.write_text(new, encoding="utf-8", newline="\n")
    pathlib.Path(args.out).write_text(json.dumps(
        {"candidates": len(cand), "kept_intentional": len(keep & set(cand)),
         "invented_hosts": invented, "mapping": mapping,
         "files_changed": changed, "substitutions": sum(subs.values()),
         "applied": args.apply}, indent=1), encoding="utf-8")
    print(f"candidates {len(cand)}, intentional kept {len(keep & set(cand))}, "
          f"invented {len(invented)}, mapping entries {len(mapping)}")
    print(f"files {'rewritten' if args.apply else 'that WOULD change'}: {changed}, "
          f"substitutions {sum(subs.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
