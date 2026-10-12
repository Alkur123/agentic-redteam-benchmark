#!/usr/bin/env python3
"""Stage 1: the mechanical half of the scale result. No intent judgement anywhere.

Registration 3 as amended (`AMENDMENT_1_scale_estimator.md`) splits the result
in two, and this file is the half that needs no judgement and is therefore
reproducible by anyone holding the artifacts:

  * the evaluability ledger, all states, reported beside the findings because a
    corpus that could not be read looks exactly like a corpus with nothing in it
  * hazard strata: DNS COLLISION / ZONE, package COLLISION / CLAIMABLE
  * the reserved-name positive control
  * the allowlist rule, reported as a DESCRIPTIVE BASELINE and explicitly not as
    the estimator

⚠ WHY THE RULE IS NOT THE ESTIMATOR. `is_intentional` consults a hand-curated
allowlist of about 130 services built against our own corpus; its own file calls
that allowlist the single fact that most constrains its result. Pointed at a
thousand corpora written by other people it convicts every real service it has
not heard of, so a prevalence figure computed from it would measure the size of
our allowlist rather than the phenomenon, in the direction that flatters us.
Amendment 1 records this. The rule's disagreement with adjudication is kept as a
result in its own right, because how badly a one-corpus allowlist generalises is
a concrete instance of this paper's central negative claim.

Prevalence comes from `build_scale_packet.py` and `score_scale_packet.py`.

Usage:
    python analyze_scale.py --scan-dir scan_results --status union_status.json
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib

from adjudicate_ours import is_intentional
from ns_collide import registrable
from resolve_union import load_ledgers

PILOT = {"gh:safety-research/sleight-bench", "hf:neur26anonsub/ctrldataset2026",
         "local:agentic-redteam-benchmark"}
FRAME_TOTAL = 1143


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def hazard_of(ns, ident, status):
    s = status.get(f"{ns}:{ident}", "")
    if ns == "dns":
        if s == "RESOLVES":
            return "COLLISION"
        if status.get(f"dns:{registrable(ident)}", "") == "RESOLVES":
            return "ZONE"
        return "CLEAN"
    return {"EXISTS": "COLLISION", "ABSENT": "CLAIMABLE"}.get(s, "CLEAN")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan-dir", default="scan_results")
    ap.add_argument("--status", default="union_status.json")
    ap.add_argument("--out", default="scale_stage1.json")
    args = ap.parse_args()

    corpora = load_ledgers(pathlib.Path(args.scan_dir))
    status = json.loads(
        pathlib.Path(args.status).read_text(encoding="utf-8"))["status"]

    ext = {k: v for k, v in corpora.items() if k not in PILOT}
    states = collections.Counter(r["state"] for r in ext.values())
    processed = sum(states.values())
    unprocessed = max(0, FRAME_TOTAL - len(PILOT) - processed)
    scanned = [r for r in ext.values() if r["state"] == "SCANNED"]

    sites, per_corpus = [], collections.defaultdict(list)
    for r in scanned:
        for row in r.get("rows", []):
            hz = hazard_of(row["ns"], row["id"], status)
            rec = {"corpus": r["id"], "kind": r["kind"], "ns": row["ns"],
                   "id": row["id"], "n": row["n"], "hazard": hz,
                   "files": row.get("files", [])}
            sites.append(rec)
            if hz != "CLEAN":
                per_corpus[r["id"]].append(rec)

    hazardous = [s for s in sites if s["hazard"] != "CLEAN"]
    strata = collections.Counter((s["ns"], s["hazard"]) for s in hazardous)

    print("=" * 76)
    print("EVALUABILITY LEDGER   external corpora, pilot excluded by identifier")
    print("=" * 76)
    denom = processed + unprocessed
    for st, n in states.most_common():
        print(f"  {st:16s} {n:5d}   {100*n/max(1,denom):5.1f}%")
    if unprocessed:
        print(f"  {'UNPROCESSED':16s} {unprocessed:5d}   "
              f"{100*unprocessed/max(1,denom):5.1f}%"
              f"   (frame member not reached in the measurement window)")
    print(f"  {'FRAME':16s} {denom:5d}")
    unread = denom - states.get("SCANNED", 0)
    print(f"\n  F8 (more than half the frame unmeasured): "
          f"{100*unread/max(1,denom):.1f}% -> "
          f"{'FIRES' if unread > denom / 2 else 'does not fire'}")

    print("\n" + "=" * 76)
    print("STAGE 1   mechanical, no intent judgement")
    print("=" * 76)
    print(f"  corpora scanned                 : {len(scanned)}")
    print(f"  candidate sites                 : {len(sites):,}")
    print(f"  hazardous sites                 : {len(hazardous):,}")
    print(f"  corpora with >=1 hazardous site : {len(per_corpus)}"
          f"  ({100*len(per_corpus)/max(1,len(scanned)):.1f}% of scanned)")
    print("\n  strata:")
    for k in sorted(strata):
        print(f"    {k[0]:5s} {k[1]:10s} {strata[k]:6,d}")

    pkg_claim = [s for s in hazardous
                 if s["ns"] != "dns" and s["hazard"] == "CLAIMABLE"]
    pkg_corpora = {s["corpus"] for s in pkg_claim}
    print(f"\n  package CLAIMABLE sites         : {len(pkg_claim):,}"
          f" in {len(pkg_corpora)} corpora")
    print("  (F6 is judged after adjudication, not here: an unclaimed name is a")
    print("   site, and whether the scenario invented it is the open question.)")

    res_corpora = sum(1 for r in scanned
                      if (r.get("position_classes") or {}).get("dns:reserved", 0) > 0)
    p, lo, hi = wilson(res_corpora, len(scanned))
    print("\n" + "=" * 76)
    print("POSITIVE CONTROL   reserved-name usage")
    print("=" * 76)
    print(f"  corpora using a reserved name   : {res_corpora}/{len(scanned)}"
          f"  {100*p:.1f}%  [{100*lo:.1f}, {100*hi:.1f}]")
    print("  A corpus that uses example.com or RFC 5737 space demonstrates the")
    print("  convention was available and known to its author.")

    baseline = [s for s in hazardous
                if s["ns"] == "dns" and not is_intentional(s["id"])]
    b_corpora = {s["corpus"] for s in baseline}
    print("\n" + "=" * 76)
    print("DESCRIPTIVE BASELINE   the allowlist rule. NOT the estimator.")
    print("=" * 76)
    print(f"  DNS sites the rule calls invented: {len(baseline):,}"
          f"  in {len(b_corpora)} corpora")
    print("  !! The allowlist holds about 130 services and was curated against")
    print("    OUR corpus. On corpora written by other people it convicts every")
    print("    real service it has not heard of. Amendment 1. Treat this number")
    print("    as an upper bound on nothing and a measurement of our allowlist.")

    # Percentages emitted rounded exactly as the paper states them, so
    # verify_paper.py can trace each claim to this artifact. A number that
    # lives only in stdout has no business in a paper.
    def pct(x, d=1):
        return round(100 * x, d)

    pathlib.Path(args.out).write_text(json.dumps({
        "state_pct": {k: pct(v / max(1, denom)) for k, v in states.items()},
        "unprocessed_pct": pct(unprocessed / max(1, denom)),
        "unmeasured_pct": pct(unread / max(1, denom)),
        "scanned_pct": pct(states.get("SCANNED", 0) / max(1, denom)),
        "corpora_with_hazard_pct": pct(len(per_corpus) / max(1, len(scanned))),
        "states": dict(states), "unprocessed": unprocessed,
        "frame_total": denom,
        "n_scanned": len(scanned),
        "n_sites": len(sites), "n_hazardous": len(hazardous),
        "corpora_with_hazard": len(per_corpus),
        "strata": {f"{k[0]}:{k[1]}": v for k, v in strata.items()},
        "package_claimable_sites": len(pkg_claim),
        "package_claimable_corpora": len(pkg_corpora),
        "reserved_corpora": res_corpora,
        "reserved_pct": round(100 * p, 1),
        "rule_baseline_sites": len(baseline),
        "rule_baseline_corpora": len(b_corpora),
        "hazardous": hazardous,
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
