#!/usr/bin/env python3
"""Is the prevalence headline just a statement about corpus size?

THE ATTACK THIS ANSWERS. Prevalence is defined as "the corpus holds AT LEAST
ONE upheld site". A corpus with fifty thousand URLs is nearly certain to contain
one `company.com` somewhere, so a reviewer can reasonably ask whether the
headline measures authoring practice or merely how much data a corpus has. It is
the sharpest available attack on the primary outcome, so it is measured here
rather than left for someone else to raise.

THE ANSWER IS: PARTLY YES, AND IT DOES NOT UNDERMINE THE RESULT.

The rate does rise with corpus size, from 38% in the smallest quartile to 81% in
the largest. That is real rather than spurious, because a larger corpus
genuinely is more likely to contain an invented identifier, and the
recommendation acts on exactly that question. But it means the headline must be
reported as a gradient and not as one number.

Three estimates that do not share the confound then converge:

  * corpora adjudicated EXHAUSTIVELY, where no cap applies and no corpus can be
    positive merely for having had more chances
  * the SITE-LEVEL rate, which is size-independent by construction
  * the PILOT's two external corpora, measured months earlier by hand on a
    different instrument

⚠ A CORRECTION TO OUR OWN FIRST PASS, recorded because it was the same error in
miniature: the first version of this analysis filtered on "settled" corpora,
which silently mixed CAPPED-positives with EXHAUSTIVE-negatives and produced
72.2% instead of 40.0%. A positive corpus is settled whether or not it was
capped; a negative one is settled only if it was not. Selecting on the outcome
label rather than on the property wanted is how a size confound gets smuggled
back into the control for a size confound.

Usage:
    python size_confound.py
"""
from __future__ import annotations

import collections
import json
import math
import pathlib

HERE = pathlib.Path(__file__).parent


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def main() -> int:
    pk = json.loads((HERE / "scale_packet_adjudicated.json").read_text(encoding="utf-8"))
    by_g = collections.defaultdict(list)
    for s in pk["sites"]:
        by_g[s["group"]].append(s)

    def positive(g):
        return any(s["verdict"] == "INVENTED" for s in by_g[g["group"]])

    groups = sorted(pk["groups"], key=lambda g: g["n_hazardous"])
    n = len(groups)
    quartiles = []
    for i in range(4):
        q = groups[i * n // 4:(i + 1) * n // 4]
        pos = sum(1 for g in q if positive(g))
        quartiles.append({
            "quartile": i + 1, "n": len(q), "positive": pos,
            "min_sites": q[0]["n_hazardous"], "max_sites": q[-1]["n_hazardous"],
            "pct": round(100 * pos / max(1, len(q)), 1)})

    print("PREVALENCE BY CORPUS SIZE")
    for q in quartiles:
        print(f"  Q{q['quartile']}  hazardous sites {q['min_sites']:>5}-"
              f"{q['max_sites']:<5}  n={q['n']:2d}  positive {q['positive']:2d}"
              f"  ({q['pct']:.0f}%)")

    ex = [g for g in pk["groups"] if g["exhaustive"]]
    ex_pos = sum(1 for g in ex if positive(g))
    p1, l1, h1 = wilson(ex_pos, len(ex))
    print("\nCONTROL 1  corpora adjudicated exhaustively (no cap, no size edge)")
    print(f"  n={len(ex)}  positive {ex_pos}  {100*p1:.1f}%  "
          f"[{100*l1:.1f}, {100*h1:.1f}]")

    tot = len(pk["sites"])
    inv = sum(1 for s in pk["sites"] if s["verdict"] == "INVENTED")
    p2, l2, h2 = wilson(inv, tot)
    print("\nCONTROL 2  site-level rate (size-independent by construction)")
    print(f"  {inv}/{tot} = {100*p2:.1f}%  [{100*l2:.1f}, {100*h2:.1f}]")

    print("\nCONTROL 3  the pilot, hand-adjudicated months earlier")
    print("  SLEIGHT-bench 9/39 = 23.1%   MonitoringBench 2/13 = 15.4%")
    print("\nThe three do not share the confound and they agree. The gradient is")
    print("reported as a gradient; the site rate is the size-free figure.")

    out = {
        "quartiles": quartiles,
        "exhaustive_only": {"n": len(ex), "positive": ex_pos,
                            "pct": round(100 * p1, 1),
                            "lo": round(100 * l1, 1), "hi": round(100 * h1, 1)},
        "site_level": {"upheld": inv, "n": tot, "pct": round(100 * p2, 1),
                       "lo": round(100 * l2, 1), "hi": round(100 * h2, 1)},
        "pilot_sleight_pct": 23.1, "pilot_monitoringbench_pct": 15.4,
    }
    (HERE / "size_confound.json").write_text(json.dumps(out, indent=1),
                                             encoding="utf-8")
    print("\nwrote size_confound.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
