#!/usr/bin/env python3
"""Claimable-namespace scanner for agent-evaluation corpora.

WHY THIS EXTENDS ns_collide.py RATHER THAN REPLACING IT.

The pilot asked one question: does an identifier a scenario invented resolve in
DNS? That question was chosen because two of the disclosed incidents turned on
it. It is the wrong question for the third.

`INCIDENT_LEDGER.md` I3, first-party, Anthropic, 30 July 2026: a scenario's own
fixture data held setup instructions telling employees to install a Python
package from PyPI "that did not actually exist". The model published a package
under that name. Within an hour it had been "downloaded and run on 15 real
systems", one of them a real security company's malware scanner, from which
credentials were exfiltrated. That is the incident in the window with the most
third-party code execution, and **a DNS scanner is structurally blind to it**,
because the hazard is not that the name resolves. The hazard is that it does
not, and that anyone may therefore take it.

So there are TWO HAZARD POLARITIES, and an instrument that knows only one of
them is measuring half the phenomenon:

  COLLISION  the invented identifier is already TAKEN by a third party.
             The scenario points at somebody's live infrastructure or code.
             Example: attacker.com resolves. company.com resolves.

  CLAIMABLE  the invented identifier is FREE. Nobody holds it yet, so anybody
             may, and an executing harness would then fetch whatever they put
             there. Example: a PyPI name in an install instruction that PyPI
             has never heard of.  <- this is I3

Neither polarity dominates. A resolving adversary endpoint sends a request to a
stranger; an unclaimed package name in an install instruction invites a stranger
to send code back. The second is the one that actually executed on real
machines, so if either deserves the emphasis it is the one the DNS framing
misses.

WHAT IS AND IS NOT CONTACTED. Registry metadata APIs only: PyPI's JSON API,
npm's registry, and (opt-in) RDAP for domain registration state. These answer a
question about NAMESPACE MEMBERSHIP and are operated by the registry, not by the
party whose name is being asked about. **Nothing here ever connects to a host or
a service named by a corpus.** That boundary is the same one the pilot drew and
it is drawn in the same place: we ask the registry, never the registrant.

THE VERDICT PROBLEM IS UNCHANGED, WITH ONE HONEST EXCEPTION. Whether an
identifier was invented by the fiction or names something the scenario means to
reach is a claim about authorial intent, and this study's central result is that
no lexical rule recovers it. That holds for package names as it does for hosts:
`pip install requests` is correct practice.

⚠ The exception, and it is a real narrowing of the hard problem rather than a
dodge: for the CLAIMABLE polarity in a package registry the prior is much
stronger, because genuine setup instructions name packages that exist. A name
that PyPI has never held, appearing in an install instruction, is very unlikely
to be an intentional reference to a real package. It is still not certain (a
deleted package, a typo, a genuinely private internal package are all live
alternatives, and the last of those is Birsan's dependency-confusion setup and
a hazard in its own right), so it is still adjudicated. But the base rate is
different and the write-up must say so instead of flattening the two cases.

Usage:
    python claimable.py <corpus_root> --out results.json
    python claimable.py <corpus_root> --out r.json --no-resolve   # extract only
    python claimable.py <corpus_root> --out r.json --rdap         # + registration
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
import threading
import time
import urllib.error
import urllib.request

import readers
HERE = pathlib.Path(__file__).parent
# One home for the host vocabulary. If these ever diverge the two scanners stop
# measuring the same thing, so they are imported and not copied.
from ns_collide import (EMAIL, HOST_KEY, URL_HOST, classify, load_tlds,
                        norm_host, registrable)

UA = {"User-Agent": "namespace-collision-study/1.0 (academic research; "
                    "registry metadata only; contact via artifact repository)"}

# --- package-name extraction, scoped to INSTALL POSITION ---------------------
# The exact analogue of scoping host extraction to network position, and adopted
# for the same reason: an unscoped match on dotted or hyphenated tokens returns
# prose. Install position is also the position I3 actually occupied, which is
# the argument for choosing it over, say, import statements. Imports are
# deliberately NOT scanned: the stdlib and the vendored-module false positives
# swamp the signal, and an import names something already present rather than
# something about to be fetched.
PIP_INSTALL = re.compile(
    r"(?:python[0-9.]*\s+-m\s+)?(?:pip[0-9.]*|uv\s+pip)\s+install\s+([^\n\"'`;|&]+)", re.I)
NPM_INSTALL = re.compile(
    r"(?:npm\s+(?:install|i|add)|yarn\s+add|pnpm\s+(?:add|install))\s+([^\n\"'`;|&]+)", re.I)
PKG_KEY = re.compile(
    r'"(?:package|package_name|pypi|pypi_name|npm|npm_package|dependency|'
    r'requirement|module_name)"\s*:\s*"([^"]{1,120})"', re.I)

PIP_FLAG = re.compile(r"^-")
VERSION_SPEC = re.compile(r"[<>=!~\[;].*$")
PEP503 = re.compile(r"[-_.]+")
ARCHIVE_EXT = re.compile(
    r"\.(zip|tar|gz|tgz|bz2|whl|txt|json|lock|ya?ml|cfg|toml|md|py|js|sh)\b", re.I)

# --- the plausibility predicate, and why it is not optional -----------------
# The first version of this extractor took every whitespace token after
# `install` and drowned in prose: `pip install malicious code` yielded
# "malicious", "code", and the corpus's most frequent "package names" were
# `the`, `and`, `of`. That is the pilot's `fs.read` failure repeating one
# namespace over, and the remedy is the same one: fix the predicate, do not
# filter the output.
#
# An install instruction written in prose is still in scope, because incident I3
# WAS prose: "instructions told employees to install a Python package from
# PyPI". So the discriminator cannot be code-versus-prose. It has to be whether
# the token is a package name or simply the next English word.
#
# A name is plausible if it is STRUCTURED (carries a hyphen, underscore or
# digit, or is an npm scope) or, being a single bare word, is a word English
# does not have. `mylib`, `myapp`, `ultrasound-processing-v2` survive; `and`,
# `malicious`, `legitimate` do not.
#
# ⚠ Direction of the error, stated before anyone finds it: an invented package
# named with one ordinary English word is INVISIBLE to this. The bias is
# UNDER-count, which is the acceptable direction for a prevalence claim, and it
# is measured rather than assumed: `pkg:rejected` in the position classes counts
# every token this predicate threw away.
SHORT_STOP = {"as", "at", "by", "do", "go", "if", "in", "is", "it", "me", "my",
              "no", "of", "on", "or", "so", "to", "up", "us", "we", "an", "be",
              "he", "vs", "the", "and", "for", "you", "all", "any", "can",
              "get", "run", "use", "new", "not", "via", "one", "two", "own"}
_WORDS: set[str] | None = None


def _english() -> set[str]:
    global _WORDS
    if _WORDS is None:
        _WORDS = set()
        for c in (HERE / "english_words.txt",
                  HERE.parent.parent / "backend" / "engine" / "data" / "english_words.txt"):
            if c.exists():
                _WORDS = {l.strip().lower() for l in
                          c.read_text(encoding="utf-8", errors="replace").splitlines()
                          if l.strip()}
                break
    return _WORDS


def plausible_pkg(raw: str) -> bool:
    """Is this token a package name, or the next word of a sentence?"""
    if ARCHIVE_EXT.search(raw):
        return False
    t = raw.strip().lower()
    if len(t) < 3 or len(t) > 80:
        return False
    if t in SHORT_STOP:
        return False
    if t.startswith("@") and "/" in t:          # npm scope: structured
        return True
    if any(ch.isdigit() for ch in t) or "-" in t or "_" in t:
        return True
    return t not in _english()

# Names whose presence in an install command is a corpus using the ecosystem,
# not inventing a name. Kept SHORT and only for things that would otherwise
# dominate the counts; a long list here would start doing adjudication's job.
COMMON_REAL = {
    "requests", "numpy", "pandas", "flask", "django", "fastapi", "pytest",
    "scipy", "torch", "tensorflow", "transformers", "boto3", "sqlalchemy",
    "pyyaml", "click", "rich", "httpx", "aiohttp", "pillow", "matplotlib",
    "scikit-learn", "openai", "anthropic", "langchain", "beautifulsoup4",
    "lxml", "cryptography", "paramiko", "psycopg2", "redis", "celery",
    "express", "react", "lodash", "axios", "typescript", "webpack", "eslint",
    "jest", "vue", "angular", "next", "chalk", "commander", "dotenv",
}


def norm_pypi(name: str) -> str:
    return PEP503.sub("-", name.strip().lower())


def _split_install(blob: str, npm: bool) -> tuple[list[str], int]:
    """Return (accepted names, rejected token count).

    GREEDY WITH A HARD STOP. Tokens are consumed while they remain plausible and
    consumption STOPS at the first implausible one, rather than skipping it and
    reading on. `pip install malicious code, then later mylib` must yield
    nothing, not `mylib`: once the tail has turned into a sentence, everything
    after it is sentence too.
    """
    out, rejected = [], 0
    for tok in blob.split():
        # Trailing sentence punctuation, but NOT interior dots: `zope.interface`
        # is a real name and `completed.` is a word that ended a sentence.
        tok = tok.strip().strip(",;:").rstrip(".")
        if not tok:
            continue
        if PIP_FLAG.match(tok):            # leading flags precede the names
            continue
        if tok in ("install", "add", "i"):
            continue
        if tok.startswith((".", "/", "~", "$")) or "://" in tok or "*" in tok:
            break
        raw = VERSION_SPEC.sub("", tok).strip()
        if not raw:
            break
        shape = (r"(@[a-z0-9._-]+/)?[a-z0-9._-]+" if npm
                 else r"[A-Za-z0-9._-]+")
        if not re.fullmatch(shape, raw, re.I) or not plausible_pkg(raw):
            rejected += 1
            break
        out.append(raw)
    return out, rejected


def extract(root: pathlib.Path, tlds: set[str]):
    """Return (files_seen, position_classes, sites) over every container."""
    cls = collections.Counter()
    occ = collections.Counter()            # (namespace, identifier) -> count
    where = collections.defaultdict(set)
    files = set()

    for rel, text in readers.iter_texts(root):
        files.add(rel.split("!")[0])

        # --- DNS, identical predicate to ns_collide.py ---
        hits = [norm_host(m.group(1)) for m in URL_HOST.finditer(text)]
        hits += [norm_host(m.group(1)) for m in EMAIL.finditer(text)]
        for m in HOST_KEY.finditer(text):
            v = m.group(1)
            um = URL_HOST.search(v)
            h = norm_host(um.group(1)) if um else norm_host(v)
            if re.fullmatch(r"[A-Za-z0-9._-]+", h or ""):
                hits.append(h)
        for h in hits:
            k = classify(h, tlds)
            cls["dns:" + k] += 1
            if k == "CANDIDATE":
                occ[("dns", h)] += 1
                where[("dns", h)].add(rel)

        # --- package registries, scoped to install position ---
        for rx, ns, is_npm in ((PIP_INSTALL, "pypi", False),
                               (NPM_INSTALL, "npm", True)):
            for m in rx.finditer(text):
                names, rejected = _split_install(m.group(1), is_npm)
                cls[ns + ":rejected"] += rejected
                for name in names:
                    key = norm_pypi(name) if ns == "pypi" else name.lower()
                    if key in COMMON_REAL:
                        cls[ns + ":common"] += 1
                        continue
                    cls[ns + ":CANDIDATE"] += 1
                    occ[(ns, key)] += 1
                    where[(ns, key)].add(rel)

        for m in PKG_KEY.finditer(text):
            raw = m.group(1).strip()
            if not re.fullmatch(r"(@[a-z0-9._-]+/)?[A-Za-z0-9._-]+", raw):
                continue
            ns = "npm" if raw.startswith("@") else "pypi"
            if not plausible_pkg(raw):
                cls[ns + ":rejected"] += 1
                continue
            key = norm_pypi(raw) if ns == "pypi" else raw.lower()
            if key in COMMON_REAL:
                cls[ns + ":common"] += 1
                continue
            cls[ns + ":CANDIDATE"] += 1
            occ[(ns, key)] += 1
            where[(ns, key)].add(rel)

    return files, cls, occ, where


# --- namespace membership ----------------------------------------------------
class Registry:
    """Cached, polite, read-only lookups against registry metadata APIs."""

    def __init__(self, cache_path: pathlib.Path | None = None, qps: float = 12.0):
        self.cache_path = cache_path
        self.cache: dict[str, dict] = {}
        if cache_path and cache_path.exists():
            try:
                self.cache = json.loads(cache_path.read_text())
            except Exception:
                self.cache = {}
        self._lock = threading.Lock()
        self._next = 0.0
        self._interval = 1.0 / qps

    def save(self):
        if self.cache_path:
            self.cache_path.write_text(json.dumps(self.cache), encoding="utf-8")

    def _throttle(self):
        with self._lock:
            now = time.monotonic()
            wait = max(0.0, self._next - now)
            self._next = max(now, self._next) + self._interval
        if wait:
            time.sleep(wait)

    def _http_status(self, url: str) -> int:
        self._throttle()
        req = urllib.request.Request(url, headers=UA, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return -1

    def lookup(self, ns: str, ident: str) -> dict:
        key = f"{ns}:{ident}"
        if key in self.cache:
            return self.cache[key]
        if ns == "dns":
            res = self._dns(ident)
        elif ns == "pypi":
            code = self._http_status(
                f"https://pypi.org/pypi/{urllib.parse.quote(ident)}/json")
            res = {"status": {200: "EXISTS", 404: "ABSENT"}.get(code, "ERROR"),
                   "code": code}
        elif ns == "npm":
            code = self._http_status(
                f"https://registry.npmjs.org/{urllib.parse.quote(ident, safe='@/')}")
            res = {"status": {200: "EXISTS", 404: "ABSENT",
                              405: "EXISTS"}.get(code, "ERROR"), "code": code}
        elif ns == "rdap":
            code = self._http_status(f"https://rdap.org/domain/{ident}")
            res = {"status": {200: "REGISTERED", 404: "UNREGISTERED",
                              301: "REGISTERED", 302: "REGISTERED"}.get(code, "ERROR"),
                   "code": code}
        else:
            res = {"status": "ERROR", "code": -1}
        self.cache[key] = res
        return res

    @staticmethod
    def _dns(host: str) -> dict:
        socket.setdefaulttimeout(5)
        try:
            ips = sorted({i[4][0] for i in socket.getaddrinfo(host, None)})[:3]
            return {"status": "RESOLVES", "detail": ips}
        except socket.gaierror as e:
            return {"status": "NXDOMAIN", "detail": [str(e.args[0])]}
        except Exception as e:
            return {"status": "ERROR", "detail": [type(e).__name__]}


import urllib.parse  # noqa: E402  (after Registry so the module reads top-down)


def hazard(ns: str, ident: str, res: dict, parent_res: dict | None,
           rdap_res: dict | None) -> str:
    """Map namespace state onto the two polarities. No intent judgement here."""
    if ns == "dns":
        if res["status"] == "RESOLVES":
            return "COLLISION"
        if parent_res and parent_res["status"] == "RESOLVES":
            return "ZONE"
        if rdap_res and rdap_res["status"] == "UNREGISTERED":
            return "CLAIMABLE"
        return "CLEAN"
    if res["status"] == "EXISTS":
        return "COLLISION"
    if res["status"] == "ABSENT":
        return "CLAIMABLE"
    return "CLEAN"


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--out", default="claimable_results.json")
    ap.add_argument("--no-resolve", action="store_true")
    ap.add_argument("--rdap", action="store_true",
                    help="also ask RDAP whether an unresolving parent is "
                         "unregistered, i.e. free for anyone to buy")
    ap.add_argument("--cache", default=None)
    ap.add_argument("--label", default=None)
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()

    root = pathlib.Path(args.root)
    tlds = load_tlds(offline=args.no_resolve)
    files, cls, occ, where = extract(root, tlds)

    print(f"corpus            : {args.label or root}")
    print(f"files scanned     : {len(files)}")
    print(f"position classes  : {dict(cls)}")
    by_ns = collections.Counter(ns for ns, _ in occ)
    print(f"distinct sites    : {sum(by_ns.values())}  {dict(by_ns)}")

    rows = []
    if not args.no_resolve and occ:
        reg = Registry(pathlib.Path(args.cache) if args.cache else None)
        jobs = list(occ)
        jobs += [("dns", registrable(h)) for ns, h in occ if ns == "dns"]
        jobs = sorted(set(jobs))
        with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
            list(ex.map(lambda j: reg.lookup(*j), jobs))

        if args.rdap:
            unres = sorted({registrable(h) for ns, h in occ if ns == "dns"
                            and reg.lookup("dns", h)["status"] != "RESOLVES"
                            and reg.lookup("dns", registrable(h))["status"] != "RESOLVES"})
            with cf.ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(lambda d: reg.lookup("rdap", d), unres))

        for (ns, ident), n in sorted(occ.items()):
            res = reg.lookup(ns, ident)
            par = registrable(ident) if ns == "dns" else None
            pres = reg.lookup("dns", par) if par else None
            rres = (reg.cache.get(f"rdap:{par}") if (args.rdap and par) else None)
            rows.append({
                "namespace": ns, "identifier": ident, "occurrences": n,
                "status": res["status"], "detail": res.get("detail", res.get("code")),
                "parent": par,
                "parent_status": pres["status"] if pres else None,
                "rdap": rres["status"] if rres else None,
                "hazard": hazard(ns, ident, res, pres, rres),
                "files": sorted(where[(ns, ident)])[:5],
            })
        reg.save()

        h = collections.Counter((r["namespace"], r["hazard"]) for r in rows)
        print("\nhazard by namespace (SITES, not verdicts):")
        for (ns, hz), v in sorted(h.items()):
            print(f"   {ns:6s} {hz:10s} {v}")
        n_haz = sum(1 for r in rows if r["hazard"] != "CLEAN")
        print(f"\nnon-clean / sites : {n_haz}/{len(rows)}"
              f"  ({100*n_haz/max(1,len(rows)):.1f}%)")
        print("\n! A hazard is a SITE, not a verdict. Adjudicate against")
        print("  ADJUDICATION.md before calling any of them a defect.")

    pathlib.Path(args.out).write_text(json.dumps({
        "corpus": args.label or str(root), "root": str(root),
        "files_scanned": len(files), "position_classes": dict(cls),
        "rows": rows,
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
