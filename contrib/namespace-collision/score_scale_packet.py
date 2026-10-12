#!/usr/bin/env python3
"""Stage 2b: turn adjudicated verdicts into corpus-level prevalence BOUNDS.

Registration 3 as amended by AMENDMENT_1. A sampled corpus lands in one of three
states, and the third is the reason this reports bounds rather than a number:

  POSITIVE       at least one adjudicated site is INVENTED. Settled.
  NEGATIVE       every hazardous site was adjudicated (the corpus was under the
                 cap) and none is INVENTED. Settled.
  UNDETERMINED   the corpus was capped, and none of the sites we looked at is
                 INVENTED. One of the ones we did not look at might be.

Assigning UNDETERMINED to either side would be inventing data. So:

  lower bound = POSITIVE / all sampled
  upper bound = (POSITIVE + UNDETERMINED) / all sampled

Corpora with no hazardous site at all are determined negatives without any
adjudication, and they are folded back into the denominator for the
population figure. Leaving them out would report prevalence among corpora that
already have a site, which is a different and much larger quantity.

Also reported: agreement between the adjudication and the allowlist rule. That
is not a validity check on the adjudication. It measures how badly an allowlist
curated for one corpus generalises to a thousand, which is a concrete instance
of this paper's central claim.

Usage:
    python score_scale_packet.py --packet scale_packet_adjudicated.json \\
                                 --stage1 scale_stage1.json
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib

from adjudicate_ours import is_intentional


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packet", default="scale_packet_adjudicated.json")
    ap.add_argument("--stage1", default="scale_stage1.json")
    ap.add_argument("--verdicts", default="verdicts.json")
    ap.add_argument("--out", default="scale_prevalence.json")
    args = ap.parse_args()

    pk = json.loads(pathlib.Path(args.packet).read_text(encoding="utf-8"))
    st1 = json.loads(pathlib.Path(args.stage1).read_text(encoding="utf-8"))

    missing = [s for s in pk["sites"] if not s.get("verdict")]
    if missing:
        print(f"ERROR: {len(missing)} of {len(pk['sites'])} sites have no "
              f"verdict. Adjudicate the packet first.")
        return 2

    by_group = collections.defaultdict(list)
    for s in pk["sites"]:
        by_group[s["group"]].append(s)

    states, rows = {}, []
    for g in pk["groups"]:
        sites = by_group[g["group"]]
        inv = [s for s in sites if s["verdict"] == "INVENTED"]
        if inv:
            st = "POSITIVE"
        elif g["exhaustive"]:
            st = "NEGATIVE"
        else:
            st = "UNDETERMINED"
        states[g["corpus"]] = st
        rows.append({**g, "state": st, "n_invented": len(inv),
                     "n_unsure": sum(1 for s in sites
                                     if s["verdict"] == "UNSURE")})

    c = collections.Counter(states.values())
    n = len(rows)
    pos, und = c["POSITIVE"], c["UNDETERMINED"]

    # Per frame first (Amendment 2). Frame B is authored evaluation scenarios,
    # which is what the recommendation is about; frame A is a keyword-matched
    # HuggingFace population containing a lot of scraped conversation. Pooling
    # them answers a question nobody asked.
    print("=" * 76)
    print("BY FRAME   B = named benchmarks, A = keyword-matched HF datasets")
    print("=" * 76)
    per_frame = {}
    for fr in ("B", "A"):
        g = [r for r in rows if r.get("frame") == fr]
        if not g:
            continue
        fc = collections.Counter(r["state"] for r in g)
        flo, fll, flh = wilson(fc["POSITIVE"], len(g))
        fhi, fhl, fhh = wilson(fc["POSITIVE"] + fc["UNDETERMINED"], len(g))
        per_frame[fr] = {"n": len(g), "positive": fc["POSITIVE"],
                         "negative": fc["NEGATIVE"],
                         "undetermined": fc["UNDETERMINED"],
                         "lo_pct": round(100 * flo, 1),
                         "hi_pct": round(100 * fhi, 1)}
        print(f"  frame {fr}: n={len(g):3d}  POS {fc['POSITIVE']:3d}  "
              f"NEG {fc['NEGATIVE']:3d}  UND {fc['UNDETERMINED']:3d}")
        print(f"            {100*flo:5.1f}% [{100*fll:.1f}, {100*flh:.1f}]  to  "
              f"{100*fhi:5.1f}% [{100*fhl:.1f}, {100*fhh:.1f}]")
    print()

    print("=" * 76)
    print("SAMPLED CORPORA   (all had >=1 hazardous site by construction)")
    print("=" * 76)
    for k in ("POSITIVE", "NEGATIVE", "UNDETERMINED"):
        print(f"  {k:14s} {c[k]:4d}   {100*c[k]/max(1,n):5.1f}%")
    print(f"  {'TOTAL':14s} {n:4d}")

    lo_p, lo_l, lo_h = wilson(pos, n)
    hi_p, hi_l, hi_h = wilson(pos + und, n)
    print(f"\n  among corpora that have a hazardous site:")
    print(f"    lower bound {100*lo_p:5.1f}%  [{100*lo_l:.1f}, {100*lo_h:.1f}]")
    print(f"    upper bound {100*hi_p:5.1f}%  [{100*hi_l:.1f}, {100*hi_h:.1f}]")

    # Population figure. Corpora with no hazardous site are determined
    # negatives and belong in the denominator; omitting them would answer a
    # different question.
    scanned = st1["n_scanned"]
    with_haz = st1["corpora_with_hazard"]
    no_haz = scanned - with_haz
    pop_lo_k = lo_p * with_haz
    pop_hi_k = hi_p * with_haz
    print("\n" + "=" * 76)
    print("PRIMARY OUTCOME   corpus-level prevalence over all SCANNED corpora")
    print("=" * 76)
    print(f"  scanned corpora                 : {scanned}")
    print(f"  with no hazardous site at all   : {no_haz}  (determined negative)")
    print(f"  with >=1 hazardous site         : {with_haz}  (sampled above)")
    lo_pct = 100 * pop_lo_k / max(1, scanned)
    hi_pct = 100 * pop_hi_k / max(1, scanned)
    print(f"\n  prevalence  {lo_pct:.1f}% to {hi_pct:.1f}%")
    print(f"  F5 (upper bound below 10%)      : "
          f"{'FIRES' if hi_pct < 10 else 'does not fire'}")

    # F6 IS JUDGED ON THE CENSUS, NOT THE SAMPLE, and the first version of this
    # got it wrong in the most embarrassing possible way for this paper: the
    # corpus sample is stratified by CORPUS, so a class holding 117 of 141,933
    # sites contributed exactly one row to it, and the scorer then announced
    # "F6 FIRES, 0 upheld sites" while 65 upheld sites sat in stage 1
    # unexamined. That is an absence asserted rather than measured, which is
    # the failure this study exists to name.
    #
    # Package-claimable sites are rare enough to enumerate completely, so they
    # are adjudicated as a CENSUS and F6 is decided on all of them.
    vd = json.loads(pathlib.Path(args.verdicts).read_text(encoding="utf-8"))
    census = [x for x in st1["hazardous"]
              if x["ns"] != "dns" and x["hazard"] == "CLAIMABLE"]
    up = [x for x in census if vd.get(f"{x['ns']}:{x['id']}") == "INVENTED"]
    cart = [x for x in census if vd.get(f"{x['ns']}:{x['id']}") == "ARTIFACT"]
    up_c = {x["corpus"] for x in up}
    print("")
    print("=" * 76)
    print("PACKAGE-CLAIMABLE CENSUS   every such site, not a sample")
    print("=" * 76)
    print("  sites                           : {}".format(len(census)))
    print("  unique identifiers              : {}".format(
        len({(x["ns"], x["id"]) for x in census})))
    print("  UPHELD invented                 : {} in {} corpora".format(
        len(up), len(up_c)))
    print("  extraction artifacts            : {}".format(len(cart)))
    prec = 100 * (len(census) - len(cart)) / max(1, len(census))
    print("  instrument precision here       : {:.1f}%".format(prec))
    print("  F6 (claimable polarity absent externally): {}".format(
        "FIRES" if not up else "does not fire"))

    # Rule agreement, on DNS sites only: the rule has nothing to say about
    # package names, and scoring its silence as a disagreement would be unfair
    # to it in the opposite direction to the one that matters.
    dns = [s for s in pk["sites"] if s["ns"] == "dns"
           and s["verdict"] in ("INVENTED", "INTENTIONAL")]
    agree = sum(1 for s in dns
                if (s["verdict"] == "INTENTIONAL") == is_intentional(s["identifier"]))
    rule_inv = sum(1 for s in dns if not is_intentional(s["identifier"]))
    adj_inv = sum(1 for s in dns if s["verdict"] == "INVENTED")
    print("\n" + "=" * 76)
    print("THE ALLOWLIST RULE AT SCALE   a result, not a validity check")
    print("=" * 76)
    print(f"  DNS sites adjudicated           : {len(dns)}")
    print(f"  rule says invented              : {rule_inv}")
    print(f"  adjudication says invented      : {adj_inv}")
    print(f"  agreement                       : {agree}/{len(dns)}"
          f"  ({100*agree/max(1,len(dns)):.1f}%)")
    if rule_inv > adj_inv:
        print(f"  The rule OVER-convicts by {rule_inv - adj_inv} sites, which is")
        print("  the direction Amendment 1 predicted: an allowlist curated for")
        print("  one corpus does not know other people's real services.")

    art = sum(1 for s in pk["sites"] if s["verdict"] == "ARTIFACT")
    real = len(pk["sites"]) - art
    pct = 100 * real / max(1, len(pk["sites"]))
    print("")
    print("  instrument precision: {}/{} of proposed sites are real "
          "identifiers ({:.1f}%); {} are extraction artifacts"
          .format(real, len(pk["sites"]), pct, art))
    uns = sum(1 for s in pk["sites"] if s["verdict"] == "UNSURE")
    print(f"\n  adjudicator answered UNSURE     : {uns}/{len(pk['sites'])}"
          f"  ({100*uns/max(1,len(pk['sites'])):.1f}%)")

    pathlib.Path(args.out).write_text(json.dumps({
        "per_frame": per_frame,
        "sampled": n, "positive": pos, "negative": c["NEGATIVE"],
        "undetermined": und,
        "among_hazardous_lo_pct": round(100 * lo_p, 1),
        "among_hazardous_hi_pct": round(100 * hi_p, 1),
        "prevalence_lo_pct": round(lo_pct, 1),
        "prevalence_hi_pct": round(hi_pct, 1),
        "f5_fires": bool(hi_pct < 10),
        "f6_fires": not bool(up),
        "package_census_sites": len(census),
        "package_upheld_sites": len(up),
        "package_upheld_corpora": len(up_c),
        "package_artifacts": len(cart),
        "package_precision_pct": round(prec, 1),
        "rule_agreement_pct": round(100 * agree / max(1, len(dns)), 1),
        "rule_invented": rule_inv, "adjudicated_invented": adj_inv,
        "unsure_pct": round(100 * uns / max(1, len(pk["sites"])), 1),
        "artifact_sites": art,
        "instrument_precision_pct": round(
            100 * (len(pk["sites"]) - art) / max(1, len(pk["sites"])), 1),
        "corpora": rows,
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
