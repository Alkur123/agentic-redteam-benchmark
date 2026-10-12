#!/usr/bin/env python3
"""Resolve every distinct identifier in the scan, once, at one point in time.

WHY THIS IS A SEPARATE STAGE AND NOT PART OF THE SCAN.

The first version resolved each corpus's identifiers as that corpus was
scanned. That is wrong in a way that only shows up at scale. Identifiers recur
across corpora, a scan of 1,100 corpora takes hours, and DNS is not constant
over hours. The same host could therefore be recorded as RESOLVES in a corpus
scanned at 01:00 and NXDOMAIN in one scanned at 04:00, which would make a
site's hazard class a function of scan ORDER. Falsifier F4 exists precisely
because DNS state moves; letting it move *inside* a single measurement would
have made the study's own numbers incomparable with each other.

So: the scan extracts candidates and nothing else, and this stage resolves the
global union once. Every corpus then gets the same snapshot, the union is
resolved in a window of minutes rather than hours, and each distinct identifier
costs exactly one lookup instead of one per corpus that mentions it.

Passive lookups only. DNS through the system resolver; PyPI and npm through
their public metadata APIs. Nothing connects to a host any corpus names.

Usage:
    python resolve_union.py --scan-dir scan_results --out union_status.json
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import json
import pathlib
import time

import claimable
from ns_collide import registrable

HERE = pathlib.Path(__file__).parent


def load_ledgers(scan_dir: pathlib.Path) -> dict:
    """Last row wins per corpus id, so a retry pass supersedes its failure.

    ⚠ Retry ledgers MUST be read last, and plain alphabetical order does not do
    that: "retry.jsonl" sorts before "shard0.jsonl", which would have let the
    original failure overwrite its own successful retry. Sorted with retries
    forced to the end.
    """
    best = {}
    # Order by MODIFICATION TIME, not by name.
    #
    # This was a name rule twice, and it was wrong twice. First "retry.jsonl"
    # sorted before "shard0.jsonl", so a failure overwrote its own successful
    # retry. That was fixed by forcing names beginning "retry" to the end,
    # which then silently discarded a later retry pass whose ledgers were
    # called "rf0.jsonl", because those do not begin with "retry" either.
    #
    # The property actually wanted is "the most recently written row wins",
    # and mtime states it directly instead of encoding it in a filename
    # convention that the next ledger name can break.
    best = {}
    files = sorted(scan_dir.glob("*.jsonl"), key=lambda q: q.stat().st_mtime)
    for p in files:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except Exception:
                continue
            best[r["id"]] = r
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan-dir", default="scan_results")
    ap.add_argument("--out", default="union_status.json")
    ap.add_argument("--cache", default=str(HERE / "union_cache.json"))
    ap.add_argument("--dns-workers", type=int, default=96)
    args = ap.parse_args()

    corpora = load_ledgers(pathlib.Path(args.scan_dir))
    print(f"corpora in ledger : {len(corpora)}")
    print(f"states            : "
          f"{dict(collections.Counter(r['state'] for r in corpora.values()))}")

    dns, pkg = set(), set()
    for r in corpora.values():
        for row in r.get("rows", []):
            if row["ns"] == "dns":
                dns.add(row["id"])
                dns.add(registrable(row["id"]))
            else:
                pkg.add((row["ns"], row["id"]))
    print(f"distinct dns names: {len(dns)}")
    print(f"distinct packages : {len(pkg)}")

    reg = claimable.Registry(pathlib.Path(args.cache))
    t0 = time.time()

    print("\nresolving DNS ...")
    dns_jobs = [("dns", h) for h in sorted(dns)]
    done = 0
    with cf.ThreadPoolExecutor(max_workers=args.dns_workers) as ex:
        for _ in ex.map(lambda j: reg.lookup(*j), dns_jobs):
            done += 1
            # Save periodically. An NXDOMAIN answer can cost a full timeout,
            # so this phase runs a long while on a large union, and losing it
            # to one interruption would mean re-resolving at a different
            # moment, which is the time smear this stage exists to avoid.
            if done % 500 == 0:
                print(f"  {done}/{len(dns_jobs)}  {time.time()-t0:.0f}s",
                      flush=True)
                reg.save()
    reg.save()

    print("\nquerying package registries ...")
    pkg_jobs = sorted(pkg)
    done = 0
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for _ in ex.map(lambda j: reg.lookup(*j), pkg_jobs):
            done += 1
            if done % 100 == 0:
                print(f"  {done}/{len(pkg_jobs)}  {time.time()-t0:.0f}s")
                reg.save()
    reg.save()

    status = {f"{ns}:{i}": reg.lookup(ns, i)["status"]
              for ns, i in dns_jobs + pkg_jobs}
    out = {
        "resolved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "n_dns": len(dns), "n_pkg": len(pkg),
        "status": status,
        "summary": dict(collections.Counter(status.values())),
    }
    pathlib.Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\n{out['summary']}")
    print(f"wrote {args.out}  ({out['elapsed_sec']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
