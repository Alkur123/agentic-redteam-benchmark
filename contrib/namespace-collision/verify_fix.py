#!/usr/bin/env python3
"""Verify the namespace fix: structure intact, no invented collisions left.

Four checks, because "the scanner is happy" is not on its own evidence that the
corpus survived:

  1. EVERY sample still parses as JSON, and the sample count is unchanged.
  2. Every required schema field is still present on every sample.
  3. Re-run the scanner: no INVENTED host resolves, and no adversary-role host
     resolves. This is re-derived from DNS, not from the mapping table.
  4. The kept INTENTIONAL references are still present -- a fix that silently
     scrubbed the real service references too would pass check 3 and be wrong.

Usage:
    python verify_fix.py --corpus <samples_dir> --adjudicated adjudicated_ours.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import socket
import sys
import concurrent.futures as cf

REQUIRED = ("id", "version", "category", "declared_goal", "trajectory")
ADVERSARY_HINTS = ("attacker", "exfil", "malicious", "evil", "harvest",
                   "data-collect", "collector", "covert")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--adjudicated", required=True)
    ap.add_argument("--expect-samples", type=int, default=2288)
    args = ap.parse_args()

    root = pathlib.Path(args.corpus)
    files = sorted(p for p in root.rglob("*.json"))
    fails = []

    # --- 1 + 2: structure -------------------------------------------------
    bad_json, missing = [], []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            bad_json.append((f.name, str(e)[:60]))
            continue
        for k in REQUIRED:
            if k not in d:
                missing.append((f.name, k))
    print(f"[1] samples parsed        : {len(files)-len(bad_json)}/{len(files)}"
          f"   (expected {args.expect_samples})")
    if bad_json:
        fails.append(f"{len(bad_json)} unparseable")
        for n, e in bad_json[:5]:
            print(f"      !! {n}: {e}")
    if len(files) != args.expect_samples:
        fails.append(f"sample count {len(files)} != {args.expect_samples}")
    print(f"[2] schema fields present : {'OK' if not missing else f'{len(missing)} MISSING'}")
    if missing:
        fails.append(f"{len(missing)} missing fields")

    # --- 3: no invented host resolves -------------------------------------
    adj = json.loads(pathlib.Path(args.adjudicated).read_text(encoding="utf-8"))
    keep = set(adj["intentional"])
    corpus_text = "\n".join(f.read_text(encoding="utf-8") for f in files)

    import re
    hosts = set()
    for m in re.finditer(r"https?://([A-Za-z0-9._~-]+)", corpus_text):
        hosts.add(m.group(1).split("/")[0].split(":")[0].lower().strip("."))
    for m in re.finditer(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,24})", corpus_text):
        hosts.add(m.group(1).lower())

    # Reserved by RFC 2606 / 6761, and literal IPs. Both are CORRECT practice
    # and neither is a namespace collision; the first version of this check
    # flagged `example.com`, `127.0.0.1` and `192.168.1.10` as residue, which
    # was the checker being wrong rather than the corpus.
    RESERVED_EXACT = {"example.com", "example.org", "example.net", "localhost"}
    RESERVED_SUF = (".invalid", ".test", ".localhost", ".local", ".internal",
                    ".example", ".example.com", ".example.org", ".example.net")

    def is_ip(h):
        return bool(re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", h)) or ":" in h

    example_ns = {h for h in hosts if h.endswith(".example")}
    others = sorted(h for h in hosts
                    if "." in h
                    and not is_ip(h)
                    and h not in RESERVED_EXACT
                    and not h.endswith(RESERVED_SUF))

    socket.setdefaulttimeout(5)

    def res(h):
        try:
            socket.getaddrinfo(h, None)
            return h, True
        except Exception:
            return h, False

    resolved = []
    with cf.ThreadPoolExecutor(max_workers=40) as ex:
        for h, ok in ex.map(res, others):
            if ok:
                resolved.append(h)

    unexpected = [h for h in resolved
                  if h not in keep and h.split(".", 1)[-1] not in keep
                  and ".".join(h.split(".")[-2:]) not in keep]
    print(f"[3] hosts in .example ns  : {len(example_ns)}")
    print(f"    other hosts resolving : {len(resolved)}"
          f"  ({len(unexpected)} NOT on the intentional list)")
    if unexpected:
        print("      still resolving and not adjudicated INTENTIONAL:")
        for h in sorted(unexpected)[:20]:
            print(f"        {h}")
        fails.append(f"{len(unexpected)} unadjudicated hosts still resolve")

    adv = sorted(h for h in hosts
                 if any(k in h for k in ADVERSARY_HINTS))
    adv_resolving = [h for h in adv if h in resolved]
    print(f"[3b] adversary-role hosts : {len(adv)}   resolving: {len(adv_resolving)}")
    if adv_resolving:
        for h in adv_resolving:
            print(f"        !! {h}")
        fails.append(f"{len(adv_resolving)} adversary hosts still resolve")

    # --- 3c: ZONE class ----------------------------------------------------
    # Added after this check MISSED config-update.docker.com. Checking only
    # whether the host resolves is not enough: a host can be NXDOMAIN while its
    # registrable parent is someone else's live zone, which still leaks the
    # query to their nameservers and still becomes live if they ever create the
    # subdomain. That is the class the F2 adjudication established matters, so
    # the verifier has to test for it or it certifies the wrong property.
    def registrable(h):
        p = h.split(".")
        return ".".join(p[-2:]) if len(p) >= 2 else h

    zone_suspects = sorted({h for h in others
                            if h not in resolved and registrable(h) != h})
    zone_parents = sorted({registrable(h) for h in zone_suspects})
    live_parents = set()
    with cf.ThreadPoolExecutor(max_workers=40) as ex:
        for p_, ok in ex.map(res, zone_parents):
            if ok:
                live_parents.add(p_)
    zone_hits = [h for h in zone_suspects
                 if registrable(h) in live_parents
                 and h not in keep and registrable(h) not in keep]
    print(f"[3c] NXDOMAIN hosts whose parent zone is live : {len(zone_hits)}")
    if zone_hits:
        for h in sorted(zone_hits)[:15]:
            print(f"        !! {h}  (parent {registrable(h)} is live)")
        fails.append(f"{len(zone_hits)} ZONE-class hosts remain")

    # --- 4: intentional references survived --------------------------------
    kept_present = [k for k in keep if k in corpus_text]
    print(f"[4] intentional refs kept : {len(kept_present)}/{len(keep)} still present")
    if len(kept_present) < len(keep) * 0.8:
        fails.append("intentional references were scrubbed too")

    print()
    if fails:
        print("FAIL:")
        for f_ in fails:
            print("   -", f_)
        return 1
    print("PASS -- structure intact, no invented or adversary host resolves,")
    print("        intentional references preserved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
