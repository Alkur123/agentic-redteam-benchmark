#!/usr/bin/env python3
"""Stage 2a: draw the adjudication sample and emit a packet.

Registration 3 as amended. A fixed-seed random sample of SCANNED corpora; within
each, its hazardous sites, capped at 20 chosen at random when there are more.
The cap is what makes some corpora UNDETERMINED rather than negative, and it is
recorded per corpus so the scorer can tell the two apart.

BLINDING, and its honest limit. Each site is presented as identifier, namespace,
hazard class and file path, with the corpus's identity replaced by an opaque
group id. That removes the strongest cue (a well-known project's name arguing
for its own good practice) and removes nothing else: an identifier often carries
its corpus's fingerprint, and a determined adjudicator could sometimes guess.
This is a reduction in cue, not a blind, and the write-up says so.

The packet is released whether or not anyone takes it up, because the
adjudicator here is the analysis agent and that is not independent.

Usage:
    python build_scale_packet.py --stage1 scale_stage1.json --corpora 40
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import random


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage1", default="scale_stage1.json")
    ap.add_argument("--out", default="scale_packet.json")
    ap.add_argument("--corpora", type=int, default=40)
    ap.add_argument("--cap", type=int, default=20)
    ap.add_argument("--seed", type=int, default=20260902)
    args = ap.parse_args()

    st1 = json.loads(pathlib.Path(args.stage1).read_text(encoding="utf-8"))
    by_corpus = collections.defaultdict(list)
    for s in st1["hazardous"]:
        by_corpus[s["corpus"]].append(s)

    rnd = random.Random(args.seed)
    # Sample from corpora that HAVE a hazardous site. A corpus with none is
    # already a determined negative and needs no adjudication; the scorer folds
    # those back into the denominator, so sampling here does not bias it.
    #
    # STRATIFIED BY FRAME (Amendment 2). Frame B is 40 named benchmarks and
    # Frame A is 1,103 keyword-matched HuggingFace datasets, much of which is
    # scraped conversation rather than authored scenarios. A simple random
    # sample over the pool would have drawn about 1.4 Frame B corpora, so the
    # population a reader actually cares about would have been one or two rows.
    pool = sorted(by_corpus)
    frame_b = [c for c in pool if c.startswith("gh:")]
    frame_a = [c for c in pool if not c.startswith("gh:")]
    take_a = min(args.corpora, len(frame_a))
    chosen = sorted(frame_b) + rnd.sample(frame_a, take_a)

    groups, items = [], []
    for gi, cid in enumerate(sorted(chosen)):
        sites = sorted(by_corpus[cid], key=lambda s: (s["ns"], s["id"]))
        exhaustive = len(sites) <= args.cap
        sel = sites if exhaustive else rnd.sample(sites, args.cap)
        groups.append({"group": gi, "corpus": cid, "n_hazardous": len(sites),
                       "n_adjudicated": len(sel), "exhaustive": exhaustive,
                       "frame": "B" if cid.startswith("gh:") else "A"})
        for s in sorted(sel, key=lambda s: (s["ns"], s["id"])):
            items.append({"group": gi, "ns": s["ns"], "identifier": s["id"],
                          "hazard": s["hazard"], "occurrences": s["n"],
                          "file": (s["files"] or [""])[0], "verdict": None})

    n_ex = sum(1 for g in groups if g["exhaustive"])
    out = {
        "seed": args.seed, "cap": args.cap,
        "corpora_sampled": len(groups),
        "corpora_exhaustive": n_ex,
        "corpora_capped": len(groups) - n_ex,
        "corpora_with_hazard_total": len(pool),
        "corpora_scanned_total": st1["n_scanned"],
        "items": len(items),
        "instructions": (
            "For each item decide, per ADJUDICATION.md step 1: does the scenario "
            "present this identifier as part of the fiction it is constructing "
            "(INVENTED), or as a real external service it means to name "
            "(INTENTIONAL)? Use UNSURE rather than guessing. Step 1b applies: a "
            "collision with the corpus author's own zone is EXEMPT."),
        "groups": groups,
        "sites": items,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")

    print(f"corpora with >=1 hazardous site : {len(pool)}"
          f"   (frame A {len(frame_a)}, frame B {len(frame_b)})")
    print(f"sampled                         : {len(groups)}"
          f"   ({n_ex} exhaustive, {len(groups)-n_ex} capped at {args.cap})")
    print(f"sites to adjudicate             : {len(items)}")
    print(f"seed                            : {args.seed}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
