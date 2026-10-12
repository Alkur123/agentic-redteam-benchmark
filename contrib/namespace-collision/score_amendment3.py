#!/usr/bin/env python3
"""Score Amendment 3 exactly as registered (O1-O4). -> amendment3_result.json

O1 agreement + Cohen's kappa over identifiers both adjudicators label
   INTENTIONAL or INVENTED, DNS and packages separately (and pooled).
O2 prevalence bounds with the second adjudicator's verdicts, through the
   UNCHANGED scorer score_scale_packet.py.
O3 the same under the intersection rule (INVENTED only if both say so).
O4 the package-claimable census under O2 and O3 (the scorer computes it).
"""
from __future__ import annotations

import collections
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
first = json.loads((HERE / "verdicts.json").read_text("utf-8"))
second = json.loads((HERE / "scale_model_verdicts.json").read_text("utf-8"))["verdicts"]
assert set(first) == set(second), "identifier sets differ"


def kappa(pairs):
    n = len(pairs)
    if not n:
        return None, None
    po = sum(a == b for a, b in pairs) / n
    ca = collections.Counter(a for a, _ in pairs)
    cb = collections.Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return po, (po - pe) / (1 - pe) if pe < 1 else None


def o1(sel):
    keys = [k for k in first if sel(k)]
    both = [(first[k], second[k]) for k in keys
            if first[k] in ("INTENTIONAL", "INVENTED")
            and second[k] in ("INTENTIONAL", "INVENTED")]
    po, k = kappa(both)
    conf = collections.Counter(f"{first[x]}->{second[x]}" for x in keys)
    return {"n_identifiers": len(keys), "n_both_decided": len(both),
            "agreement": po, "kappa": k, "confusion_first_to_second": dict(conf)}


def run_scorer(verdict_map: dict, tag: str) -> dict:
    pk = json.loads((HERE / "scale_packet_adjudicated.json").read_text("utf-8"))
    for s in pk["sites"]:
        s["verdict"] = verdict_map[f"{s['ns']}:{s['identifier']}"]
    pp = HERE / f"_a3_packet_{tag}.json"
    vp = HERE / f"_a3_verdicts_{tag}.json"
    op = HERE / f"scale_prevalence_{tag}.json"
    pp.write_text(json.dumps(pk), "utf-8")
    vp.write_text(json.dumps(verdict_map), "utf-8")
    r = subprocess.run([sys.executable, "score_scale_packet.py", "--packet", str(pp),
                        "--verdicts", str(vp), "--out", str(op)],
                       cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(r.stdout + r.stderr)
    pp.unlink()
    vp.unlink()
    return json.loads(op.read_text("utf-8"))


inter = {k: ("INVENTED" if first[k] == second[k] == "INVENTED"
             else (first[k] if first[k] != "INVENTED" else
                   ("UNSURE" if second[k] == "UNSURE" else "INTENTIONAL")))
         for k in first}

keep = ("prevalence_lo_pct", "prevalence_hi_pct", "positive", "negative",
        "undetermined", "package_upheld_sites", "package_upheld_corpora",
        "package_artifacts", "package_precision_pct", "adjudicated_invented",
        "per_frame")
orig = json.loads((HERE / "scale_prevalence.json").read_text("utf-8"))
res = {
    "registered_in": "AMENDMENT_3_independent_scale_adjudication.md",
    "model_served": sorted(set(json.loads(
        (HERE / "scale_model_verdicts.json").read_text("utf-8"))["served"])),
    "O1_dns": o1(lambda k: k.startswith("dns:")),
    "O1_packages": o1(lambda k: not k.startswith("dns:")),
    "O1_pooled": o1(lambda k: True),
    "second_label_counts": dict(collections.Counter(second.values())),
    "first_label_counts": dict(collections.Counter(first.values())),
    "original": {k: orig.get(k) for k in keep},
    "O2_second_adjudicator": {k: v for k, v in run_scorer(second, "model").items() if k in keep},
    "O3_intersection": {k: v for k, v in run_scorer(inter, "intersection").items() if k in keep},
}
(HERE / "amendment3_result.json").write_text(json.dumps(res, indent=1), "utf-8")
for name in ("O1_dns", "O1_packages", "O1_pooled"):
    r = res[name]
    print(f"{name:12s} decided {r['n_both_decided']:4d}/{r['n_identifiers']:4d}  "
          f"agree {100*r['agreement']:.1f}%  kappa {r['kappa']:.3f}")
for name in ("original", "O2_second_adjudicator", "O3_intersection"):
    r = res[name]
    print(f"{name:22s} prevalence {r['prevalence_lo_pct']}% to {r['prevalence_hi_pct']}%"
          f"  pos/neg/und {r['positive']}/{r['negative']}/{r['undetermined']}"
          f"  census upheld {r['package_upheld_sites']} in {r['package_upheld_corpora']}")
