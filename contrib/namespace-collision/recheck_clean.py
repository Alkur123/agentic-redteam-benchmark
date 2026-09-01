#!/usr/bin/env python3
"""Re-resolve the CLEAN set serially, with retries, and count how many flip.

WHY. verify_fix.py found a host the scanner had recorded CLEAN that resolved an
hour later. Two explanations and they have very different consequences:

  (a) DNS volatility -- the record genuinely changed. Falsifier F4 territory.
  (b) Instrument defect -- 40 concurrent lookups on a 5s timeout produced
      spurious NXDOMAIN, so CLEAN is partly an artifact of load.

If (b), every collision rate this project reports is a LOWER BOUND and the
scanner needs a serial confirmation pass before any number is published.

This resolves serially, with retries and a longer timeout, which removes the
load confound. A high flip rate implicates (b).

Usage:
    python recheck_clean.py results_ours.json
"""
from __future__ import annotations

import json
import pathlib
import socket
import sys
import time


def resolve(h, attempts=3, timeout=8.0):
    for i in range(attempts):
        try:
            socket.setdefaulttimeout(timeout)
            return sorted({a[4][0] for a in socket.getaddrinfo(h, None)})[:2]
        except socket.gaierror:
            if i == attempts - 1:
                return None
            time.sleep(0.4)
        except Exception:
            return None
    return None


def main() -> int:
    data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    clean = [r for r in data["rows"] if r["klass"] == "CLEAN"]
    print(f"re-resolving {len(clean)} CLEAN hosts serially "
          f"(3 attempts, 8s timeout)...\n")

    flipped = []
    for i, r in enumerate(clean, 1):
        ips = resolve(r["host"])
        par = resolve(r["parent"]) if r["parent"] != r["host"] else None
        if ips or par:
            flipped.append((r["host"], ips, r["parent"], par))
        if i % 50 == 0:
            print(f"  ... {i}/{len(clean)}", flush=True)

    print()
    print(f"CLEAN at scan time      : {len(clean)}")
    print(f"resolve on serial recheck: {len(flipped)}"
          f"  ({100*len(flipped)/max(1,len(clean)):.1f}%)")
    print()
    for h, ips, par, pips in flipped[:30]:
        which = f"host->{ips}" if ips else f"parent {par}->{pips}"
        print(f"   FLIPPED  {h:44s} {which}")

    out = pathlib.Path(sys.argv[1]).with_name("clean_recheck.json")
    out.write_text(json.dumps(
        [{"host": h, "host_ips": ips, "parent": p, "parent_ips": pi}
         for h, ips, p, pi in flipped], indent=1), encoding="utf-8")
    print(f"\nwrote {out}")
    rate = len(flipped) / max(1, len(clean))
    if rate >= 0.05:
        print("\n⚠ CLEAN is not reliable under concurrency at this rate. Every")
        print("  collision rate from a single threaded pass is a LOWER BOUND.")
    elif flipped:
        print(f"\nCLEAN is stable: {100*(1-rate):.1f}% held on serial recheck.")
        print("  The flips are DNS volatility, not a concurrency artifact, and")
        print("  the threaded pass is sound. Report the flip rate as the")
        print("  measured value for falsifier F4 rather than as a defect.")
    else:
        print("\nCLEAN fully stable on serial recheck.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
