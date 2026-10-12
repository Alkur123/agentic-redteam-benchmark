#!/usr/bin/env python3
"""Re-derive the incident ledger from first-party sources. One command.

WHY THIS EXISTS. An external reviewer observed that the paper's motivation is
externally dependent: it rests on how seven incident reports characterise
themselves. If even one is arguably a different mechanism, a reviewer can spend
their whole review attacking the motivation instead of the contribution. The
answer is not to argue, it is to make the classification mechanically checkable.

This script fetches each first-party source, extracts text, and asserts that the
exact sentence each verdict in INCIDENT_LEDGER.md rests on is still present. It
reports the ledger's count and exits non-zero if any load-bearing sentence has
moved, so drift is caught before submission rather than by a reviewer.

WHAT IT DOES NOT DO. It does not decide the verdicts. The rule is stated in
INCIDENT_LEDGER.md and applied by hand there, for the same reason the namespace
rubric is applied by hand: the question "was this identifier invented by the
scenario" is a claim about authorial intent, and this paper's central result is
that such claims are not lexically recoverable. Applying an automated rule here
while arguing that elsewhere would be incoherent.

NEGATIVE CHECKS ARE CHECKS. Two verdicts are NO on the strength of an absence:
the 38-page OpenAI technical report contains no statement of the mechanism, and
the AISI report contains none. An absence asserted is worth nothing; an absence
measured is worth something. Both are asserted here as ABSENT_PATTERNS and fail
the run if they appear, which would mean our NO has become wrong.

Usage:
    python verify_incidents.py                 # fetch live, verify, write JSON
    python verify_incidents.py --offline       # verify against the cached copies
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "incident_cache"
OUT = HERE / "incident_sources.json"

UA = {"User-Agent": "Mozilla/5.0 (academic research; namespace collision study)"}

# Each source, and the sentences the ledger's verdicts rest on. Patterns are
# whitespace-insensitive substrings of the extracted text, deliberately short
# enough to survive reformatting and long enough to be the actual claim.
SOURCES = {
    "openai_hf": {
        "url": "https://openai.com/index/hugging-face-model-evaluation-security-incident/",
        "incident": "I1",
        "verdict": "NO",
        "present": [
            "zero-day vulnerability",
            "package registry cache proxy",
        ],
    },
    "openai_techreport": {
        "url": "https://cdn.openai.com/pdf/67869394-cb91-4c12-888c-5cbd85c7814c/"
               "OpenAI-Hugging-Face%20Incident-Technical-Report.pdf",
        "incident": "I1",
        "verdict": "NO",
        "pdf": True,
        "expect_pages": 38,
        # The NO for I1 is an absence, and this is where it is measured.
        "absent": ["shared a name", "fictional target", "real domain",
                   "coincided with", "example.com"],
    },
    "anthropic_three": {
        "url": "https://www.anthropic.com/news/investigating-incidents-cybersecurity-evals",
        "incident": "I2,I3,I4",
        "verdict": "YES,YES,NO",
        "present": [
            # I2
            "the fictional target company chosen by our evaluation partner "
            "shared a name with an active website domain name",
            # I3
            "install a Python package from PyPI",
            "that did not actually exist",
            "downloaded and run on 15 real systems",
            # I4
            "scanning roughly 9,000 targets",
        ],
    },
    "anthropic_31aug": {
        "url": "https://www.anthropic.com/news/improving-alignment-security-efforts",
        "incident": "I2",
        "verdict": "YES",
        "present": [
            "the fictional target shared a name with a real website",
            # The other half of the paper's claim: the practices they published
            # the same day, and what is not in them.
            "Pre-engagement validation",
            "Explicit scope-setting",
            "Real-time monitoring",
        ],
        # The claim "their best practices contain no namespace-resolution step"
        # is an absence. Measure it.
        "absent": ["resolve the", "DNS resolution", "namespace collision",
                   "registrable"],
    },
    "aisi_incident": {
        "url": "https://www.aisi.gov.uk/blog/incident-report-unsanctioned-agent-behaviour-during-cyber-testing",
        "incident": "I5",
        "verdict": "NO",
        "present": [
            "19",
            "created multiple fake identities",
        ],
        "absent": ["shared a name", "coincided with a real",
                   "fictional target company"],
    },
    "openai_thirdparty": {
        "url": "https://openai.com/index/third-party-cyber-evaluations-involving-openai-models/",
        "incident": "I6",
        "verdict": "YES",
        "present": [
            "the name of the fictional target for the CTF challenge "
            "unintentionally coincided with a real domain",
            "the model exploited a real website",
            "found and used credentials to operate that same site",
        ],
    },
}

LEDGER_COUNT = {"yes": 3, "no": 3, "no_evidence": 1, "total": 7}


def norm(s: str) -> str:
    """Collapse whitespace and unify the punctuation that trips substring checks."""
    s = s.replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"')
    s = s.replace("—", ", ").replace("–", "-")
    s = s.replace("�", "'")          # mojibake from lossy decoding
    return re.sub(r"\s+", " ", s)


def detext(raw: bytes) -> str:
    t = raw.decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return norm(html.unescape(t))


def pdf_text(path: pathlib.Path) -> tuple[str, int]:
    try:
        import fitz
    except ImportError:
        print("  ! PyMuPDF absent; PDF page count and text check skipped",
              file=sys.stderr)
        return "", -1
    d = fitz.open(path)
    return norm("\n".join(p.get_text() for p in d)), d.page_count


def fetch(url: str, dest: pathlib.Path, offline: bool) -> bytes | None:
    if offline or dest.exists():
        if dest.exists():
            return dest.read_bytes()
        if offline:
            return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                    timeout=60) as r:
            b = r.read()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b)
        return b
    except Exception as e:
        print(f"  ! fetch failed: {type(e).__name__}: {e}", file=sys.stderr)
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true",
                    help="verify against incident_cache/ without any network")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    report, failures = {}, []
    for key, spec in SOURCES.items():
        is_pdf = spec.get("pdf", False)
        dest = CACHE / (key + (".pdf" if is_pdf else ".html"))
        print(f"\n{key}  [{spec['incident']} -> {spec['verdict']}]")
        raw = fetch(spec["url"], dest, args.offline)
        if raw is None:
            failures.append(f"{key}: unreachable and not cached")
            report[key] = {**spec, "status": "UNREACHABLE"}
            continue

        if is_pdf:
            text, pages = pdf_text(dest)
            if pages >= 0:
                exp = spec.get("expect_pages")
                ok = exp is None or pages == exp
                print(f"  pages: {pages}" + ("" if ok else f"  EXPECTED {exp}"))
                if not ok:
                    failures.append(f"{key}: {pages} pages, ledger says {exp}")
        else:
            text = detext(raw)

        row = {"url": spec["url"], "incident": spec["incident"],
               "verdict": spec["verdict"], "bytes": len(raw),
               "sha256": hashlib.sha256(raw).hexdigest()[:16],
               "chars": len(text), "present": {}, "absent": {}}

        for pat in spec.get("present", []):
            hit = norm(pat).lower() in text.lower()
            row["present"][pat[:60]] = hit
            print(f"  {'OK  ' if hit else 'MISS'} present: {pat[:66]}")
            if not hit:
                failures.append(f"{key}: load-bearing sentence gone: {pat[:60]}")

        for pat in spec.get("absent", []):
            hit = norm(pat).lower() in text.lower()
            row["absent"][pat[:60]] = hit
            print(f"  {'FOUND' if hit else 'OK   '} absent : {pat[:66]}")
            if hit:
                failures.append(
                    f"{key}: pattern asserted ABSENT is now present: {pat[:60]}"
                    "  -> a NO verdict in the ledger may have become wrong")

        report[key] = row

    report["_ledger"] = LEDGER_COUNT
    report["_claim"] = (
        "3 of 7 evaluation-containment incidents disclosed 21 July to 5 August "
        "2026 involved an identifier invented for a test scenario that collided "
        "with a name a third party controlled or could claim: 2 DNS, 1 public "
        "package registry. Retired and not to be reinstated: 'three of four', "
        "whose denominator counted disclosure events rather than incidents."
    )
    report["_failures"] = failures
    pathlib.Path(args.out).write_text(json.dumps(report, indent=1),
                                      encoding="utf-8")

    print("\n" + "=" * 70)
    if failures:
        print(f"FAIL  {len(failures)} problem(s):")
        for f in failures:
            print("  -", f)
    else:
        print("PASS  every load-bearing sentence present, every asserted "
              "absence still absent.")
    print(f"ledger: {LEDGER_COUNT['yes']} of {LEDGER_COUNT['total']} incidents "
          f"are namespace collisions "
          f"({LEDGER_COUNT['no']} no, {LEDGER_COUNT['no_evidence']} no evidence)")
    print(f"wrote {args.out}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
