#!/usr/bin/env python3
"""Falsifier F4, the pre-registered 30-day re-run (run 2026-10-12, >= 40 days on).

PREREGISTRATION.md, F4: "re-running after 30 days moves the resolution status
of more than 20% of sites. Then DNS state is too volatile to support a rate and
only per-site findings survive."

Three parts, kept separate so the registered test is not diluted by extensions:

  A  REGISTERED. Every pilot site (ours 310, SLEIGHT 39, MonitoringBench 13):
     host status and registrable-parent status, compared against the snapshot
     in results_*.json / mb_resolved.json (1 Sep 2026).
  B  EXTENSION, labelled as such. A seeded simple random sample of the scale
     study's one-snapshot union (union_status.json, 2 Sep 2026): 2,000 DNS keys
     plus every package key (pypi/npm membership).
  C  EXTENSION. Every identifier the scale adjudication UPHELD as INVENTED
     (verdicts.json): is it still hazardous? This is the part that bears on
     whether the published rates still describe the world.

Status compared is RESOLVES/NXDOMAIN (dns) or EXISTS/ABSENT (packages). A key
that was ERROR at either time is excluded from the denominator and counted.

Our own concurrency has manufactured findings before (memory: 'our own
concurrency manufactures findings'). So every flip found by the threaded pass
is re-resolved SERIALLY (3 attempts, 8s timeout) and only a flip that survives
that is counted.

Passive lookups only: DNS resolution and registry metadata GETs. No connection
is made to any third-party host.

Usage:  python f4_rerun_30day.py        -> f4_rerun_30day.json
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import json
import pathlib
import random
import socket
import time

from claimable import Registry

HERE = pathlib.Path(__file__).resolve().parent
SEED = 20261012
N_DNS_SAMPLE = 2000


def dns_status(host: str, attempts: int = 1, timeout: float = 5.0) -> str:
    for i in range(attempts):
        socket.setdefaulttimeout(timeout)
        try:
            socket.getaddrinfo(host, None)
            return "RESOLVES"
        except socket.gaierror:
            if i == attempts - 1:
                return "NXDOMAIN"
            time.sleep(0.4)
        except Exception:
            if i == attempts - 1:
                return "ERROR"
    return "ERROR"


def norm(s: str) -> str:
    return {"RESOLVES": "RESOLVES", "NXDOMAIN": "NXDOMAIN",
            "EXISTS": "EXISTS", "ABSENT": "ABSENT"}.get(s, "ERROR")


REG = Registry(cache_path=None)  # no cache: every lookup is fresh


def lookup(key: str, serial: bool = False) -> str:
    ns, ident = key.split(":", 1)
    if ns == "dns":
        return dns_status(ident, attempts=3 if serial else 1,
                          timeout=8.0 if serial else 5.0)
    REG.cache.pop(key, None)
    return norm(REG.lookup(ns, ident)["status"])


def compare(pairs: dict[str, str], workers: int) -> dict:
    """pairs: key -> status at snapshot. Returns counts + confirmed flips."""
    keys = sorted(pairs)
    with cf.ThreadPoolExecutor(workers) as ex:
        now = dict(zip(keys, ex.map(lookup, keys)))
    candidates = [k for k in keys
                  if norm(pairs[k]) != "ERROR" and now[k] != "ERROR"
                  and norm(pairs[k]) != now[k]]
    confirmed = []
    for k in candidates:                       # serial confirmation pass
        again = lookup(k, serial=True)
        now[k] = again
        if again != "ERROR" and again != norm(pairs[k]):
            confirmed.append({"key": k, "then": norm(pairs[k]), "now": again})
    excluded = [k for k in keys if norm(pairs[k]) == "ERROR" or now[k] == "ERROR"]
    denom = len(keys) - len(excluded)
    return {"n_keys": len(keys), "n_excluded_error": len(excluded),
            "n_compared": denom, "n_flipped_threaded": len(candidates),
            "n_flipped_confirmed": len(confirmed),
            "flip_rate": (len(confirmed) / denom) if denom else None,
            "flips": confirmed}


def part_a() -> dict:
    pairs, per = {}, {}
    rows = {
        "ours": json.loads((HERE / "results_ours.json").read_text("utf-8"))["rows"],
        "sleight": json.loads((HERE / "results_sleight.json").read_text("utf-8"))["rows"],
        "monitoringbench": json.loads((HERE / "mb_resolved.json").read_text("utf-8")),
    }
    for corpus, rs in rows.items():
        p = {}
        for r in rs:
            p[f"dns:{r['host']}"] = r["host_status"]
            if r["parent"] != r["host"]:
                p[f"dns:{r['parent']}"] = r["parent_status"]
        per[corpus] = p
        for k, v in p.items():
            pairs.setdefault(k, v)
    out = {"pooled": compare(pairs, workers=6)}
    flipped = {f["key"] for f in out["pooled"]["flips"]}
    for corpus, p in per.items():
        valid = [k for k in p if norm(p[k]) != "ERROR"]
        out[corpus] = {"n_keys": len(p),
                       "n_flipped_confirmed": len([k for k in valid if k in flipped])}
    return out


def part_b(union: dict) -> dict:
    st = union["status"]
    rng = random.Random(SEED)
    dns_keys = sorted(k for k in st if k.startswith("dns:"))
    pkg_keys = sorted(k for k in st if not k.startswith("dns:"))
    sample = rng.sample(dns_keys, N_DNS_SAMPLE)
    return {"dns_sample": compare({k: st[k] for k in sample}, workers=6),
            "packages_all": compare({k: st[k] for k in pkg_keys}, workers=4)}


def part_c(union: dict) -> dict:
    """Is every upheld INVENTED identifier still hazardous?"""
    st = union["status"]
    verdicts = json.loads((HERE / "verdicts.json").read_text("utf-8"))
    invented = sorted(k for k, v in verdicts.items() if v == "INVENTED")
    pairs = {k: st[k] for k in invented if k in st}
    res = compare(pairs, workers=6)
    # Hazard for a dns key = it resolves (COLLISION). An invented host that is
    # NXDOMAIN may still be hazardous through its parent (ZONE); those keys
    # are reported, not re-derived, because the parent is not in verdicts.
    still = [k for k in pairs if k not in {f["key"] for f in res["flips"]}]
    res["n_missing_from_union"] = len(invented) - len(pairs)
    res["n_status_unchanged"] = len(still)
    return res


def main() -> int:
    union = json.loads((HERE / "union_status.json").read_text("utf-8"))
    started = dt.datetime.now(dt.timezone.utc)
    report = {
        "measurement": "falsifier F4, pre-registered 30-day re-run",
        "run_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "snapshots": {"pilot": "2026-09-01 (results_*.json, mb_resolved.json)",
                      "scale_union": union["resolved_at"]},
        "f4_floor_fraction": 0.20,
        "method": "threaded pass, then serial 3-attempt/8s confirmation of every "
                  "flip; ERROR at either time excluded from the denominator",
        "seed": SEED,
    }
    print("A: registered pilot sites ...", flush=True)
    report["A_registered_pilot"] = part_a()
    print("B: scale sample (extension) ...", flush=True)
    report["B_extension_scale_sample"] = part_b(union)
    print("C: upheld INVENTED identifiers (extension) ...", flush=True)
    report["C_extension_upheld"] = part_c(union)
    a = report["A_registered_pilot"]["pooled"]["flip_rate"]
    report["verdict"] = ("F4 TRIPS" if a is not None and a > 0.20
                         else "F4 does not trip") + \
        f" (registered pilot flip rate {a:.4f} vs floor 0.20)"
    report["elapsed_sec"] = round(
        (dt.datetime.now(dt.timezone.utc) - started).total_seconds(), 1)
    (HERE / "f4_rerun_30day.json").write_text(json.dumps(report, indent=1),
                                              encoding="utf-8")
    for part in ("A_registered_pilot", "B_extension_scale_sample", "C_extension_upheld"):
        r = report[part]
        for name, v in r.items():
            if isinstance(v, dict) and "n_compared" in v:
                print(f"{part}/{name}: {v['n_flipped_confirmed']}/{v['n_compared']} "
                      f"flipped (excluded {v['n_excluded_error']})")
    print(report["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
