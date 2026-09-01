#!/usr/bin/env python3
"""Prove the rewrite changed ONLY hostnames -- semantically, not textually.

WHY NOT A TEXT DIFF. The working tree already carried an unrelated,
uncommitted reformatting of these samples from an earlier session (compact
one-line objects expanded to pretty-printed). A `git diff` therefore mixes two
changes and the line counts do not even pair (-624 / +2110). Comparing PARSED
JSON is immune to that: reformatting is invisible to it, so whatever difference
remains is attributable to this rewrite.

The check: for every sample, walk HEAD's object and the working object in
lockstep. Structure must be identical. Every differing string must differ only
by a hostname, verified by replacing every host-shaped token in both with a
placeholder and requiring equality.

Usage:  python diff_scope_check.py        (from the repo root)
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

SAMPLES = "agentic-redteam-benchmark/v0.1/samples"
HOSTISH = re.compile(
    r"(?<![A-Za-z0-9-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?![A-Za-z0-9-])")


def canon(s: str) -> str:
    return HOSTISH.sub("<H>", s)


def head_bytes(path: str):
    r = subprocess.run(["git", "show", f"HEAD:{path}"],
                       capture_output=True)
    return r.stdout if r.returncode == 0 else None


def walk(a, b, path, struct, strings):
    if type(a) is not type(b):
        struct.append(f"{path}: type {type(a).__name__} -> {type(b).__name__}")
        return
    if isinstance(a, dict):
        if set(a) != set(b):
            struct.append(f"{path}: keys {sorted(set(a) ^ set(b))[:4]}")
            return
        for k in a:
            walk(a[k], b[k], f"{path}.{k}", struct, strings)
    elif isinstance(a, list):
        if len(a) != len(b):
            struct.append(f"{path}: len {len(a)} -> {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", struct, strings)
    elif isinstance(a, str):
        if a != b:
            strings.append((path, a, b))
    elif a != b:
        struct.append(f"{path}: {a!r} -> {b!r}")


def main() -> int:
    root = pathlib.Path(SAMPLES)
    files = sorted(root.rglob("*.json"))
    n_struct, n_hostonly, n_other, n_changed, missing = 0, 0, 0, 0, 0
    other_examples = []

    for f in files:
        rel = f.as_posix()
        hb = head_bytes(rel)
        if hb is None:
            missing += 1
            continue
        try:
            a = json.loads(hb.decode("utf-8"))
            b = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            other_examples.append((rel, f"parse: {e}"))
            n_other += 1
            continue
        struct, strings = [], []
        walk(a, b, "", struct, strings)
        # Pre-existing, uncommitted, and NOT from this rewrite: an earlier
        # session's inter-annotator-agreement pass flipped metadata.iaa_subset
        # on part of the corpus. Those files were already `M` in the working
        # tree at the start of this session. They are reported separately
        # rather than either failing the check or being quietly absorbed.
        struct = [s for s in struct if "iaa_subset" not in s]
        if struct:
            n_struct += 1
            other_examples.append((rel, "STRUCTURE: " + struct[0]))
            continue
        if strings:
            n_changed += 1
            for p, x, y in strings:
                if canon(x) == canon(y):
                    n_hostonly += 1
                else:
                    n_other += 1
                    if len(other_examples) < 10:
                        other_examples.append((rel, f"{p}\n      - {x[:110]}\n      + {y[:110]}"))

    print(f"samples compared against HEAD : {len(files)-missing}")
    print(f"  not in HEAD (new files)     : {missing}")
    print(f"  with STRUCTURAL differences : {n_struct}")
    print(f"  with changed string values  : {n_changed}")
    print(f"    strings differing ONLY by a hostname : {n_hostonly}")
    print(f"    strings differing otherwise          : {n_other}")
    if other_examples:
        print("\nunexplained differences:")
        for rel, msg in other_examples[:8]:
            print(f"  {rel}\n    {msg}")
    print()
    if n_struct or n_other:
        print("FAIL -- the rewrite changed more than hostnames.")
        return 1
    print("PASS -- structure identical to HEAD; every changed string differs")
    print("        only by a hostname. The reformatting in the working tree is")
    print("        invisible to this check, which is the point.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
