#!/usr/bin/env python3
"""Re-derive the external corpora counts under the CORRECTED adjudication rule.

The SLEIGHT "~7" and MonitoringBench "2" in the first write-up were hand counts
produced by the reasoning the F2 second adjudication then falsified: they were
made while `is_intentional` still tested the registrable parent, so invented
hosts under real zones were being read as intentional references. Those numbers
cannot go into a paper as they stand.

This applies the shipped rule -- the same function that adjudicates our own
corpus -- to both external candidate sets, so all three corpora are counted by
one rule rather than by one rule and two recollections.

Usage:
    python rederive_external.py
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import adjudicate_ours as A  # noqa: E402


def rows_of(path: pathlib.Path):
    if not path.exists():
        return []
    d = json.loads(path.read_text(encoding="utf-8"))
    return d["rows"] if isinstance(d, dict) and "rows" in d else d


def report(name, path):
    rows = rows_of(path)
    if not rows:
        print(f"{name}: no data at {path.name}")
        return None
    colliding = [r for r in rows if r.get("klass") != "CLEAN"]
    invented = [r for r in colliding if not A.is_intentional(r["host"])]
    intentional = [r for r in colliding if A.is_intentional(r["host"])]

    print(f"\n=== {name} ===")
    print(f"  candidates            : {len(rows)}")
    print(f"  colliding             : {len(colliding)}")
    print(f"  INTENTIONAL (kept)    : {len(intentional)}")
    print(f"  INVENTED-and-colliding: {len(invented)}"
          f"   ({100*len(invented)/len(rows):.1f}% of candidates)")
    if invented:
        print("  the invented set:")
        for r in sorted(invented, key=lambda r: -r.get("occurrences", 0)):
            print(f"     [{r.get('klass','?'):9s}] {r.get('occurrences',0):5d}x "
                  f"{r['host']}")
    return {"candidates": len(rows), "colliding": len(colliding),
            "intentional": len(intentional), "invented": len(invented),
            "invented_hosts": [r["host"] for r in invented]}


def main() -> int:
    out = {}
    out["sleight"] = report("SLEIGHT-bench", HERE / "results_sleight.json")
    out["monitoringbench"] = report("MonitoringBench", HERE / "mb_resolved.json")

    (HERE / "external_rederived.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print("\nwrote external_rederived.json")
    print("\nNOTE: denominators are small (39 and 13) and the MonitoringBench")
    print("figure rests on a 30-episode sample. These are order-of-magnitude")
    print("statements, and the paper must say so wherever they appear.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
