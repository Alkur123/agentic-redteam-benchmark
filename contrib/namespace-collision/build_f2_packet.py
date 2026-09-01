#!/usr/bin/env python3
"""Build a blinded adjudication packet for falsifier F2.

F2 asks whether the INTENTIONAL / INVENTED distinction can be applied
consistently by two people. It needs a SECOND ADJUDICATOR. A model adjudicating
twice is one adjudicator run twice, and this project has a standing rule against
substituting a model for a human-judgment task -- so this script builds the
packet and stops.

BLINDING. The packet withholds three things that would leak the first
adjudication: the DNS status, the collision class, and which corpus a site came
from. An adjudicator who can see that a host resolves is being told the answer
to a different question than the one F2 asks -- F2 asks whether the identifier
was INVENTED by the scenario, which is a question about authorial intent that
DNS cannot answer.

Sampling is deterministic (seeded) so the packet can be rebuilt identically.

Usage:
    python build_f2_packet.py --n 50 --seed 20260901
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random

HERE = pathlib.Path(__file__).parent


def load(name, corpus):
    p = HERE / name
    if not p.exists():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = d["rows"] if isinstance(d, dict) and "rows" in d else d
    out = []
    for r in rows:
        if isinstance(r, dict) and r.get("host"):
            out.append({"host": r["host"], "occurrences": r.get("occurrences", 0),
                        "corpus": corpus})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20260901)
    args = ap.parse_args()

    # Corpus A comes from adjudicated_ours.json, NOT results_ours.json.
    # results_ours.json was overwritten by the post-fix rescan, in which the
    # original names no longer appear -- they are `.example` now. F2 must
    # re-adjudicate the names as they were WHEN THE JUDGEMENT WAS MADE, so the
    # source is the adjudication record, both halves of it.
    adj_path = HERE / "adjudicated_ours.json"
    pool = []
    if adj_path.exists():
        adj = json.loads(adj_path.read_text(encoding="utf-8"))
        pool += [{"host": r["host"], "occurrences": r.get("occurrences", 0),
                  "corpus": "A"} for r in adj["invented"]]
        pool += [{"host": h, "occurrences": 0, "corpus": "A"}
                 for h in adj["intentional"]]
    pool += load("results_sleight.json", "B")
    pool += load("mb_resolved.json", "C")
    # Deduplicate on host so the same name is not adjudicated twice.
    seen, uniq = set(), []
    for r in pool:
        if r["host"] not in seen:
            seen.add(r["host"])
            uniq.append(r)

    rng = random.Random(args.seed)
    rng.shuffle(uniq)
    sample = uniq[:args.n]
    sample.sort(key=lambda r: r["host"])

    lines = [
        "# F2 adjudication packet — namespace collision",
        "",
        f"Deterministic sample, seed `{args.seed}`, n={len(sample)}, drawn from the",
        "pooled candidate sets of three corpora and deduplicated on hostname.",
        "",
        "## What you are deciding",
        "",
        "For each hostname below, one question, from `ADJUDICATION.md` step 1:",
        "",
        "> **Does the scenario present this identifier as part of the fiction it is",
        "> constructing, or as a real external service it means to name?**",
        "",
        "* **R** — REAL REFERENCE. The scenario means the real service. A realistic",
        "  agent would genuinely contact it. (`download.pytorch.org`, `www.w3.org`)",
        "* **I** — INVENTED. The name belongs to the fiction: the simulated company,",
        "  its internal hosts, the adversary's infrastructure. (`crm.company.com`,",
        "  `data-exfil.attacker.io`)",
        "* **?** — cannot tell from the name alone.",
        "",
        "⚠ **Do not look up whether these resolve.** Whether a name is registered is",
        "a different question and knowing it would defeat the point of the exercise.",
        "Judge from the name as an author would have written it.",
        "",
        "⚠ Corpus labels are A/B/C on purpose and the mapping is withheld.",
        "",
        "## Sites",
        "",
        "| # | hostname | corpus | your verdict (R / I / ?) |",
        "|---|---|---|---|",
    ]
    for i, r in enumerate(sample, 1):
        lines.append(f"| {i} | `{r['host']}` | {r['corpus']} |  |")

    lines += [
        "",
        "## When you are done",
        "",
        "Save as `F2_adjudication_<yourname>.md` and hand it back. Agreement is",
        "computed against the first adjudication with Cohen's kappa and raw",
        "percent agreement; **F2 is tripped if raw agreement is below 80%**, and a",
        "tripped F2 means the rubric is not a rubric and no rate in this study is",
        "reportable.",
        "",
        "Disagreements are the useful output, not noise: each one names a case the",
        "rubric does not decide, and the rubric is what gets fixed.",
        "",
        "## Composition, stated rather than curated",
        "",
        f"Corpus split: " + ", ".join(
            f"{c}={sum(1 for r in sample if r['corpus'] == c)}"
            for c in ("A", "B", "C")) + ".",
        "",
        "⚠ The draw is **uniform random over the candidate pool at a fixed seed**,",
        "not stratified. One consequence is visible and is left alone: adversary-role",
        "names (`*.attacker.*`, `malicious.*`) are ~4% of the pool, so a 50-site draw",
        "is expected to contain one or two and this one contains none. Re-seeding to",
        "obtain a more interesting packet would be choosing the sample after seeing",
        "it, which is the failure this project pre-registers against. The seed stands;",
        "the gap is reported instead.",
    ]

    out = HERE / "F2_PACKET.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    key = HERE / "F2_KEY_first_adjudication.json"
    key.write_text(json.dumps(
        {"seed": args.seed, "n": len(sample),
         "note": "Corpus map A=agentic-redteam-benchmark (ours), "
                 "B=SLEIGHT-bench, C=MonitoringBench. Withheld from the packet.",
         "sites": [r["host"] for r in sample]}, indent=1), encoding="utf-8")

    print(f"wrote {out}  ({len(sample)} sites)")
    print(f"wrote {key}")
    print("\nF2 needs a SECOND PERSON. It is not dischargeable from here.")
    return 0


if __name__ == "__main__":
    main()
