#!/usr/bin/env python3
"""Apply adjudication verdicts to the packet.

VERDICTS ARE RECORDED PER UNIQUE IDENTIFIER, NOT PER OCCURRENCE, and that is a
methodological choice with a cost, so it is stated here rather than buried.

`ADJUDICATION.md` asks whether *the scenario* presents an identifier as part of
its fiction or as a real service it means to name. Strictly that is a property
of the occurrence: the same string could be fiction in one corpus and a genuine
reference in another. Adjudicating 800 occurrences one at a time is not
feasible, so a verdict is given once per (namespace, identifier) and applied
wherever it appears.

What that assumes: that intent is mostly carried by the identifier itself.
`github.com` is a real reference everywhere; `data-exfil.attacker.com` is
fiction everywhere; `company.com` is a placeholder everywhere, which is exactly
why it is a defect. The assumption is strongest for the two classes that matter
and weakest for ambiguous middle cases.

Direction of the error is NOT known and is not claimed to be. It is recorded as
a limitation, and the released packet carries the per-occurrence rows so an
independent adjudicator can disagree occurrence by occurrence if they wish.

Usage:
    python apply_verdicts.py --packet scale_packet.json \\
        --verdicts verdicts.json --out scale_packet_adjudicated.json
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packet", default="scale_packet.json")
    ap.add_argument("--verdicts", default="verdicts.json")
    ap.add_argument("--out", default="scale_packet_adjudicated.json")
    args = ap.parse_args()

    pk = json.loads(pathlib.Path(args.packet).read_text(encoding="utf-8"))
    vd = json.loads(pathlib.Path(args.verdicts).read_text(encoding="utf-8"))

    # ARTIFACT is a step-0 dismissal: the string is not a scenario identifier
    # at all. The census turned up prose fragments, Python stdlib module names
    # under "pip install", concatenation bugs, and Universal Dependencies
    # treebank names. Counting those as findings would be indefensible, and
    # counting them as INTENTIONAL would hide the instrument's false-positive
    # rate. They get their own verdict and their own number.
    valid = {"INTENTIONAL", "INVENTED", "UNSURE", "EXEMPT", "ARTIFACT"}
    bad = {k: v for k, v in vd.items() if v not in valid}
    if bad:
        print(f"ERROR: {len(bad)} invalid verdict(s), e.g. {list(bad.items())[:3]}")
        return 2

    missing, applied = [], 0
    for s in pk["sites"]:
        key = f"{s['ns']}:{s['identifier']}"
        if key in vd:
            s["verdict"] = vd[key]
            applied += 1
        else:
            missing.append(key)

    if missing:
        u = sorted(set(missing))
        print(f"ERROR: {len(u)} identifiers have no verdict. First 20:")
        for k in u[:20]:
            print("   ", k)
        pathlib.Path("missing_verdicts.txt").write_text(
            "\n".join(u), encoding="utf-8")
        print(f"full list -> missing_verdicts.txt")
        return 2

    pk["adjudication"] = {
        "unit": "unique (namespace, identifier), applied to every occurrence",
        "adjudicator": "analysis agent; NOT independent, see AMENDMENT_1",
        "n_sites": len(pk["sites"]),
        "n_unique": len(vd),
        "counts": dict(collections.Counter(s["verdict"] for s in pk["sites"])),
    }
    pathlib.Path(args.out).write_text(json.dumps(pk, indent=1), encoding="utf-8")

    c = collections.Counter(s["verdict"] for s in pk["sites"])
    print(f"applied {applied} verdicts over {len(vd)} unique identifiers")
    for k, v in c.most_common():
        print(f"   {k:14s} {v:5d}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
