#!/usr/bin/env python3
"""Re-attempt corpora that ended SKIPPED_FETCH, serially.

WHY THIS IS NOT CHERRY-PICKING, since it looks like it could be. The retry set
is chosen by a recorded terminal STATE, never by an outcome: nothing about what
a corpus contains is known when it is selected, because the fetch is what
failed. Re-running a failed fetch cannot bias a rate the way re-running a
disappointing measurement would.

WHY IT IS NEEDED. The first sharded run fetched with three concurrent
processes, and GitHub's anonymous tarball endpoint failed 26 of 29 requests
while HuggingFace failed 4 of 46 over the same window. That is our own
concurrency being throttled, not a property of the corpora, and reporting it as
SKIPPED_FETCH would push a measurement artifact into the evaluability ledger
and inflate the unmeasured fraction that falsifier F8 is judged on.

Results append to a separate ledger. The analysis takes the LAST row per corpus
id, so a successful retry supersedes its own earlier failure and the failure
stays visible in the file.

Usage:
    python retry_failed.py --scan-dir scan_results [--kind gh]
"""
from __future__ import annotations

import argparse
import json
import pathlib

import scan_frame
from resolve_union import load_ledgers

HERE = pathlib.Path(__file__).parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan-dir", default="scan_results")
    ap.add_argument("--frame", default=str(HERE / "corpus_frame.json"))
    ap.add_argument("--kind", default=None, choices=["gh", "hf"])
    ap.add_argument("--ledger", default="retry.jsonl")
    ap.add_argument("--fetch-budget", type=float, default=0.0,
                    help="per-corpus wall-clock fetch cap, seconds")
    ap.add_argument("--pause", type=float, default=8.0,
                    help="seconds between fetches; serial and polite, since "
                         "impatience is what caused the failures being retried")
    args = ap.parse_args()

    scan_dir = pathlib.Path(args.scan_dir)
    current = load_ledgers(scan_dir)
    failed = {k for k, v in current.items() if v["state"] == "SKIPPED_FETCH"
              and (args.kind is None or v["kind"] == args.kind)}
    print(f"corpora currently SKIPPED_FETCH: {len(failed)}")
    if not failed:
        return 0

    frame = json.loads(pathlib.Path(args.frame).read_text(encoding="utf-8"))
    todo = [c for c in frame["corpora"] if c["id"] in failed]

    # Reuse phase_scan for one corpus at a time so the retry runs exactly the
    # same code path as the original attempt. A retry through a second
    # implementation would be a different measurement.
    # phase_scan takes the whole list and resumes from its own ledger, so one
    # call drains all of them, through exactly the code path that failed.
    scan_frame.phase_scan({"corpora": todo}, str(scan_dir), 0,
                          str(HERE / "retry_cache.json"),
                          skip_pilot=True, extract_only=True,
                          shard=None, ledger_name=args.ledger,
                          pause=args.pause, force=True,
                          fetch_budget=args.fetch_budget)

    after = load_ledgers(scan_dir)
    still = sum(1 for k in failed if after[k]["state"] == "SKIPPED_FETCH")
    print(f"\nrecovered {len(failed) - still} of {len(failed)}; "
          f"{still} remain SKIPPED_FETCH and are reported as such")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
