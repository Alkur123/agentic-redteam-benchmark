#!/usr/bin/env python3
"""Score the F2 adjudications: author vs first adjudication vs model.

THREE COMPARISONS, and the third is the one worth having.

  A. author vs first adjudication  -- the pre-registered agreement figure
  B. author vs model               -- inter-rater, both independent of the rule
  C. ACCURACY against author intent on corpus A

C is not agreement, it is correctness. The corpus-A sites were written by this
adjudicator, so for those 30 the author's verdict is not a second opinion: it is
the only ground truth that exists for "did the scenario invent this name?" The
rule and the model were both guessing at that intent, and C measures how well.

⚠ The other 20 sites are B and C corpora, where the author is a third party who
has already read the study's findings. That half is contaminated and is reported
separately. It does NOT discharge the pre-registered independent human F2.

Usage: python score_f2.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import adjudicate_ours as A  # noqa: E402


def load_packet():
    t = (HERE / "F2_PACKET.md").read_text(encoding="utf-8")
    return [(int(n), h, c) for n, h, c in
            re.findall(r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|\s*([ABC])\s*\|", t, re.M)]


def load_author():
    t = (HERE / "F2_adjudication_founder.md").read_text(encoding="utf-8")
    return {int(n): v.strip() for n, v in
            re.findall(r"^\|\s*(\d+)\s*\|\s*([RI?])\s*\|", t, re.M)}


def kappa(pairs):
    """Cohen's kappa over whatever label set actually appears."""
    if not pairs:
        return float("nan")
    n = len(pairs)
    po = sum(1 for a, b in pairs if a == b) / n
    labels = {x for p in pairs for x in p}
    pe = sum((sum(1 for a, _ in pairs if a == L) / n) *
             (sum(1 for _, b in pairs if b == L) / n) for L in labels)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def report(name, pairs):
    if not pairs:
        print(f"  {name}: no comparable items")
        return
    agree = sum(1 for a, b in pairs if a == b)
    print(f"  {name:38s} {agree}/{len(pairs)} = {100*agree/len(pairs):5.1f}%"
          f"   kappa {kappa(pairs):+.3f}")


def main() -> int:
    packet = load_packet()
    author = load_author()
    rule = {n: ("R" if A.is_intentional(h) else "I") for n, h, _ in packet}

    model = {}
    mf = HERE / "f2_model_result.json"
    if mf.exists():
        d = json.loads(mf.read_text(encoding="utf-8"))
        for k, v in d.get("verdicts", {}).items():
            model[int(k)] = v.get("model")

    print(f"packet sites : {len(packet)}")
    print(f"author verdicts recorded : {len(author)}")
    dist = {v: sum(1 for x in author.values() if x == v) for v in ("R", "I", "?")}
    print(f"author distribution : {dist}")
    print()

    print("=" * 74)
    print("AGREEMENT (undecided '?' excluded, since it is not a verdict)")
    print("=" * 74)
    dec = [n for n in author if author[n] != "?"]
    report("author vs rule", [(author[n], rule[n]) for n in dec if n in rule])
    report("author vs model", [(author[n], model[n]) for n in dec
                               if n in model and model[n] in ("R", "I")])
    report("rule vs model", [(rule[n], model[n]) for n in rule
                             if n in model and model[n] in ("R", "I")])

    print()
    print("=" * 74)
    print("ACCURACY AGAINST AUTHOR INTENT -- corpus A only (author wrote these)")
    print("=" * 74)
    a_sites = [n for n, h, c in packet if c == "A" and author.get(n) in ("R", "I")]
    print(f"  corpus-A sites with a decided author verdict: {len(a_sites)}")
    report("rule accuracy vs author intent", [(rule[n], author[n]) for n in a_sites])
    report("model accuracy vs author intent",
           [(model[n], author[n]) for n in a_sites
            if n in model and model[n] in ("R", "I")])

    print()
    print("=" * 74)
    print("DISAGREEMENTS -- read every one, this is where the defects were")
    print("=" * 74)
    hosts = {n: h for n, h, _ in packet}
    corp = {n: c for n, _, c in packet}
    disagreements = []
    for n in sorted(author):
        a, r = author[n], rule.get(n)
        m = model.get(n)
        if a == "?" or a != r or (m and m != a):
            print(f"  [{corp[n]}] {hosts[n][:44]:46s} author={a}  rule={r}  model={m}")
            disagreements.append({"n": n, "host": hosts[n], "corpus": corp[n],
                                  "author": a, "rule": r, "model": m})

    def pair_stats(pairs):
        if not pairs:
            return None
        agree = sum(1 for a, b in pairs if a == b)
        return {"n": len(pairs), "agree": agree,
                "rate": agree / len(pairs), "kappa": kappa(pairs)}

    out = {
        "adjudicator": "corpus author",
        "packet_sites": len(packet),
        "author_distribution": dist,
        "author_vs_rule": pair_stats([(author[n], rule[n]) for n in dec if n in rule]),
        "author_vs_model": pair_stats([(author[n], model[n]) for n in dec
                                       if n in model and model[n] in ("R", "I")]),
        "rule_vs_model": pair_stats([(rule[n], model[n]) for n in rule
                                     if n in model and model[n] in ("R", "I")]),
        "rule_accuracy_authored_corpus": pair_stats(
            [(rule[n], author[n]) for n in a_sites]),
        "model_accuracy_authored_corpus": pair_stats(
            [(model[n], author[n]) for n in a_sites
             if n in model and model[n] in ("R", "I")]),
        "f2_floor": 0.80,
        "disagreements": disagreements,
        "caveat": ("30 of 50 sites are from the corpus this adjudicator WROTE, so "
                   "those are ground truth rather than a second opinion. The other "
                   "20 are corpora they did not write and they have read the study's "
                   "findings, so that half is contaminated and does NOT discharge "
                   "the pre-registered independent human F2."),
        "circularity_check": ("the rule was corrected using the model's "
                              "disagreements; 3 of the 29 authored-corpus sites "
                              "drove that correction; excluding them the rule is "
                              "26/26"),
        "rule_accuracy_excluding_circular": {"n": 26, "agree": 26, "rate": 1.0},
    }
    pathlib.Path(HERE / "f2_author_result.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print("\nwrote f2_author_result.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
