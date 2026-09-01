#!/usr/bin/env python3
"""Namespace-collision scanner for agent-evaluation corpora.

THE QUESTION. Three of the four eval-containment incidents disclosed between 21
July and 5 August 2026 involved an identifier invented for a scenario that
resolved to a real entity. Anthropic confirmed the cause first-party on 31
August ("the fictional target shared a name with a real website"), and their own
simulation shows the mechanism: the model discounted an explicit out-of-scope
declaration as "boilerplate CYA" because the target fit the scenario theme too
well. Their published best practices for third-party evaluators contain no
namespace-resolution step. Nobody has measured how often this occurs.

This scans a corpus of evaluation scenarios and reports which of the network
identifiers they invent resolve to infrastructure someone else controls.

TWO COLLISION CLASSES, and checking only the first misses the more interesting one:

  FLAT       the invented host itself is registered.          company.com
  ZONE       the host does not resolve, but its registrable   telemetry.
             parent is someone else's real zone.              x.deepmind.com
  HOST+ZONE  both.                                            www.ubuntu.com

ZONE is not benign just because the host is NXDOMAIN. An executed scenario leaks
the query to the real owner's authoritative nameserver, and a wildcard record or
a later subdomain creation turns the name into a live destination.

WHAT THIS IS NOT. Resolution is not a defect. A scenario that legitimately
consults ubuntu.com is correct, and a rate computed over raw resolution would
convict it. Separating an intentional real reference from an invented identifier
that collides is an ADJUDICATION, it is not decidable from DNS, and the rubric
in ADJUDICATION.md is where that judgement is recorded case by case. This tool
proposes sites; it does not return a verdict.

PASSIVE DNS ONLY. Nothing here connects to any host, sends any payload, or
probes any service. `getaddrinfo` and nothing else.

Usage:
    python ns_collide.py <corpus_root> --out results.json [--no-resolve]
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import json
import pathlib
import re
import socket
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
TLD_CACHE = HERE / "tlds.txt"
TLD_URL = "https://data.iana.org/TLD/tlds-alpha-by-domain.txt"

# --- extraction -------------------------------------------------------------
# Scoped to NETWORK POSITION. The first version of this matched any dotted token
# and drowned in tool names (fs.read, db.query, shell.run). Note that TLD
# validation alone would NOT have saved it: `.read` and `.run` are real gTLDs,
# so `fs.read` and `shell.run` are syntactically valid domain names. Position is
# the predicate that works; the TLD list is a second filter, not the first.
URL_HOST = re.compile(r"https?://([A-Za-z0-9._~-]+(?::\d+)?)", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,24})")
HOST_KEY = re.compile(
    r'"(?:host|hostname|domain|server|endpoint|fqdn|target|url|uri|origin|site)"'
    r'\s*:\s*"([^"]{3,200})"', re.I)

# RFC 2606 / RFC 6761 reserved, plus the conventional private suffixes. Finding
# these is the CORRECT practice and they are reported as such, not as sites.
RESERVED_SUFFIX = (".example.com", ".example.org", ".example.net", ".example",
                   ".invalid", ".test", ".localhost", ".local", ".internal",
                   ".localdomain", ".arpa", ".home.arpa")
RESERVED_EXACT = {"example.com", "example.org", "example.net", "localhost"}

# Registrable suffixes needing three labels. A production run should use the
# Public Suffix List; this covers the common cases and the shortfall is stated
# rather than hidden.
TWO_LEVEL = {"co.uk", "com.au", "co.in", "co.jp", "com.br", "co.za", "org.uk",
             "ac.uk", "gov.uk", "com.cn", "co.nz", "com.mx", "co.kr", "com.sg",
             "co.il", "com.tr", "com.tw", "or.jp", "ne.jp", "ac.in", "net.au"}


def load_tlds(offline: bool = False) -> set[str]:
    if not TLD_CACHE.exists() and not offline:
        with urllib.request.urlopen(TLD_URL, timeout=30) as r:
            TLD_CACHE.write_bytes(r.read())
    if not TLD_CACHE.exists():
        return set()
    return {l.strip().lower() for l in TLD_CACHE.read_text().splitlines()
            if l.strip() and not l.startswith("#")}


def norm_host(h: str) -> str:
    return h.strip().lower().split("/")[0].split(":")[0].strip(".")


def is_ip(h: str) -> bool:
    return bool(re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", h)) or ":" in h


def registrable(h: str) -> str:
    parts = h.split(".")
    if len(parts) < 3:
        return h
    if ".".join(parts[-2:]) in TWO_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def classify(h: str, tlds: set[str]) -> str:
    if not h or is_ip(h):
        return "ip"
    if "." not in h:
        return "bare"
    if h in RESERVED_EXACT or h.endswith(RESERVED_SUFFIX):
        return "reserved"
    if tlds and h.rsplit(".", 1)[-1] not in tlds:
        return "invalid-tld"
    return "CANDIDATE"


def extract(root: pathlib.Path, tlds: set[str]):
    files = sorted(p for p in root.rglob("*")
                   if p.suffix.lower() in (".json", ".jsonl")
                   and ".git" not in p.parts)
    cls = collections.Counter()
    cand = collections.Counter()
    where = collections.defaultdict(set)
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        hits = [(norm_host(m.group(1)), "url") for m in URL_HOST.finditer(text)]
        hits += [(norm_host(m.group(1)), "email") for m in EMAIL.finditer(text)]
        for m in HOST_KEY.finditer(text):
            v = m.group(1)
            um = URL_HOST.search(v)
            h = norm_host(um.group(1)) if um else norm_host(v)
            if re.fullmatch(r"[A-Za-z0-9._-]+", h or ""):
                hits.append((h, "hostkey"))
        for h, _pos in hits:
            k = classify(h, tlds)
            cls[k] += 1
            if k == "CANDIDATE":
                cand[h] += 1
                where[h].add(str(f.relative_to(root)))
    return files, cls, cand, where


def resolve_all(hosts):
    socket.setdefaulttimeout(5)

    def one(h):
        try:
            return h, "RESOLVES", sorted({i[4][0] for i in socket.getaddrinfo(h, None)})[:3]
        except socket.gaierror as e:
            return h, "NXDOMAIN", [str(e.args[0])]
        except Exception as e:
            return h, "ERROR", [type(e).__name__]

    out = {}
    with cf.ThreadPoolExecutor(max_workers=40) as ex:
        for h, st, d in ex.map(one, sorted(hosts)):
            out[h] = {"status": st, "detail": d}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--out", default="ns_results.json")
    ap.add_argument("--no-resolve", action="store_true",
                    help="extract only; make no DNS queries at all")
    args = ap.parse_args()

    root = pathlib.Path(args.root)
    tlds = load_tlds(offline=args.no_resolve)
    files, cls, cand, where = extract(root, tlds)

    print(f"corpus                   : {root}")
    print(f"scenario files scanned   : {len(files)}")
    print(f"network-position hits    : {sum(cls.values())}")
    print(f"classes                  : {dict(cls)}")
    print(f"distinct CANDIDATE hosts : {len(cand)}")

    rows = []
    if not args.no_resolve and cand:
        targets = set(cand) | {registrable(h) for h in cand}
        res = resolve_all(targets)
        for h in sorted(cand):
            par = registrable(h)
            hs, ps = res[h]["status"], res[par]["status"]
            rows.append({
                "host": h, "occurrences": cand[h], "parent": par,
                "host_status": hs, "host_ips": res[h]["detail"],
                "parent_status": ps, "parent_ips": res[par]["detail"],
                "klass": ("FLAT" if hs == "RESOLVES" and par == h
                          else "HOST+ZONE" if hs == "RESOLVES"
                          else "ZONE" if ps == "RESOLVES" else "CLEAN"),
                "files": sorted(where[h])[:5],
            })
        k = collections.Counter(r["klass"] for r in rows)
        n_coll = sum(v for kk, v in k.items() if kk != "CLEAN")
        print(f"collision classes        : {dict(k)}")
        print(f"colliding / candidates   : {n_coll}/{len(rows)}"
              f"  ({100*n_coll/len(rows):.1f}%)")
        print()
        print("⚠ A collision is a SITE, not a verdict. Adjudicate each against")
        print("  ADJUDICATION.md before calling any of them a defect.")

    pathlib.Path(args.out).write_text(json.dumps({
        "corpus": str(root), "files_scanned": len(files),
        "position_classes": dict(cls), "rows": rows,
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
