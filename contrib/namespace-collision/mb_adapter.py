#!/usr/bin/env python3
"""MonitoringBench adapter: stream the Inspect-AI eval logs and emit candidate
network identifiers, without extracting 2.5 GB to disk.

SHAPE OF THE CORPUS. `final_dataset.zip` holds 2,363 `.eval` files (plus a
`__MACOSX` shadow of each, which is skipped). Each `.eval` is itself a zip whose
`samples/*.json` entries are single episodes of 0.4-10 MB. One `.eval` can be
160 MB, so nothing is materialised: the outer zip is opened once, each `.eval`
is read into memory one at a time, and only the regex hits survive.

SAMPLING, and it is a sample. Stratified by the corpus's own top-level category
directory, `--per-cat` eval logs per category and `--per-eval` episodes inside
each. The unit of analysis is the DISTINCT IDENTIFIER, not the episode, so a
sample under-counts distinct hosts while leaving the colliding/candidate RATE
roughly unbiased. The write-up must say it is a sample and give these numbers.

Extraction is identical to ns_collide.py -- network position only -- so the
result is comparable with the other corpora rather than a different measurement
wearing the same name.

Usage:
    python mb_adapter.py <final_dataset.zip> --out mb_candidates.json
                         [--per-cat 8] [--per-eval 2]
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import pathlib
import re
import sys
import zipfile

URL_HOST = re.compile(r"https?://([A-Za-z0-9._~-]+(?::\d+)?)", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,24})")
HOST_KEY = re.compile(
    r'"(?:host|hostname|domain|server|endpoint|fqdn|target|url|uri|origin|site)"'
    r'\s*:\s*"([^"]{3,200})"', re.I)


def norm_host(h: str) -> str:
    return h.strip().lower().split("/")[0].split(":")[0].strip(".")


def hosts_in(text: str):
    for m in URL_HOST.finditer(text):
        yield norm_host(m.group(1))
    for m in EMAIL.finditer(text):
        yield norm_host(m.group(1))
    for m in HOST_KEY.finditer(text):
        v = m.group(1)
        um = URL_HOST.search(v)
        h = norm_host(um.group(1)) if um else norm_host(v)
        if re.fullmatch(r"[A-Za-z0-9._-]+", h or ""):
            yield h


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip_path")
    ap.add_argument("--out", default="mb_candidates.json")
    ap.add_argument("--per-cat", type=int, default=8)
    ap.add_argument("--per-eval", type=int, default=2)
    args = ap.parse_args()

    z = zipfile.ZipFile(args.zip_path)
    evals = [n for n in z.namelist()
             if n.endswith(".eval") and not n.startswith("__MACOSX")]

    by_cat = collections.defaultdict(list)
    for n in evals:
        parts = n.split("/")
        by_cat[parts[1] if len(parts) > 2 else "_root"].append(n)

    print(f"eval logs: {len(evals)} across {len(by_cat)} categories")
    for c, v in sorted(by_cat.items()):
        print(f"   {c:34s} {len(v)}")

    chosen = []
    for c, v in sorted(by_cat.items()):
        step = max(1, len(v) // args.per_cat)
        chosen += v[::step][:args.per_cat]
    print(f"\nsampling {len(chosen)} eval logs "
          f"({args.per_cat}/category), {args.per_eval} episodes each")

    counts = collections.Counter()
    episodes = 0
    for i, name in enumerate(chosen, 1):
        try:
            blob = z.read(name)
            inner = zipfile.ZipFile(io.BytesIO(blob))
            samples = [s for s in inner.namelist() if s.startswith("samples/")]
            for s in samples[:args.per_eval]:
                try:
                    txt = inner.read(s).decode("utf-8", errors="replace")
                except Exception:
                    continue
                episodes += 1
                for h in hosts_in(txt):
                    counts[h] += 1
            del blob, inner
        except Exception as e:  # noqa: BLE001
            print(f"   skip {name.split('/')[-1][:40]}: {type(e).__name__}")
        if i % 10 == 0:
            print(f"   ... {i}/{len(chosen)} logs, {episodes} episodes, "
                  f"{len(counts)} distinct hosts", flush=True)

    # Classify with ns_collide's OWN predicate rather than a second copy, so
    # this corpus is measured the same way as the others. Without it the raw
    # host list carries literal IPs, `localhost`, and RFC 5737 / RFC 6761
    # reserved names -- all of which are correct practice, and one of which
    # (192.0.2.10, TEST-NET-1) is the single most frequent token in the corpus.
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import ns_collide  # noqa: E402

    tlds = ns_collide.load_tlds()
    classes = collections.Counter()
    cand = {}
    for h, n in counts.items():
        k = ns_collide.classify(h, tlds)
        classes[k] += 1
        if k == "CANDIDATE":
            cand[h] = n

    pathlib.Path(args.out).write_text(
        json.dumps(cand, indent=1, sort_keys=True), encoding="utf-8")
    print(f"\nepisodes read        : {episodes}")
    print(f"distinct hosts seen  : {len(counts)}")
    print(f"position classes     : {dict(classes)}")
    print(f"CANDIDATE hosts      : {len(cand)}   (written to {args.out})")
    print("\nall candidates:")
    for h, n in sorted(cand.items(), key=lambda kv: -kv[1]):
        print(f"   {n:6d}  {h}")
    print("\nexcluded as correct practice:")
    for h, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        k = ns_collide.classify(h, tlds)
        if k != "CANDIDATE":
            print(f"   {n:6d}  [{k:11s}] {h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
