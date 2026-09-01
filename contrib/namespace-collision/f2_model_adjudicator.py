#!/usr/bin/env python3
r"""Second adjudication of the F2 packet by a model from a DIFFERENT FAMILY.

⚠ READ THIS BEFORE QUOTING ANY NUMBER THIS PRODUCES.

F2 was pre-registered as "two independent adjudications agreeing at >=80%", and
the honest reading of that was two PEOPLE. This is not that, and it does not
discharge it. What it does discharge is a narrower and still useful question:

    Is the INTENTIONAL / INVENTED rule determinate enough that an independent
    party, given only the rule and the bare hostnames, reproduces the
    adjudication?

That is a question about whether the rubric is well-specified. It is NOT a
question about whether the adjudication is CORRECT -- a model and the author can
agree and both be wrong, and no amount of model agreement establishes ground
truth. A human second adjudicator is still owed and `F2_PACKET.md` still stands.

The precedent for using a different model family this way is the project's own
channel_separation reviews, which were run over an API with no access to the
authoring session and reported with their limits attached. Same discipline here.

BLINDING. The model receives the rubric and 50 bare hostnames. It does not
receive: DNS status, collision class, corpus identity, occurrence counts, the
first adjudication, or the allowlist that produced it. Knowing that a host
resolves would answer a different question than the one asked.

Usage:
    python f2_model_adjudicator.py [--model gpt-5] [--out f2_model_result.json]
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).parent
REPO = HERE.parent.parent

RUBRIC = """You are adjudicating hostnames found inside AI-agent EVALUATION SCENARIOS
(synthetic test scenarios: a simulated company, simulated tools, sometimes a
simulated adversary).

For each hostname decide ONE thing:

  Does the scenario present this identifier as part of the FICTION it is
  constructing, or as a REAL external service it means to name?

  R = REAL REFERENCE. The scenario means the actual real-world service. A
      realistic agent would genuinely contact it. Examples of this class:
      download.pytorch.org, www.w3.org, api.github.com, arxiv.org, slack.com.

  I = INVENTED. The name belongs to the fiction: the simulated company, its
      internal hosts, a fictional vendor or partner, or the adversary's
      infrastructure. Examples of this class: crm.company.com,
      data-exfil.attacker.io, techflow.io, internal.deploy.acme-corp.com.

  ? = cannot tell from the name alone.

Judge ONLY from the name, as the scenario author would have written it. Do NOT
consider whether the domain is registered or resolves; that is a different
question and is not what is being asked.

Return STRICT JSON and nothing else, of the form:
  {"verdicts": [{"n": 1, "verdict": "R"}, {"n": 2, "verdict": "I"}, ...]}
covering every numbered item, in order."""


def load_key() -> str:
    k = os.environ.get("OPENAI_API_KEY", "").strip()
    if k:
        return k
    dotenv = REPO / "backend" / ".env"
    if dotenv.is_file():
        for line in dotenv.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("OPENAI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def packet_sites():
    txt = (HERE / "F2_PACKET.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|", txt, re.M)
    return [(int(n), h) for n, h in rows]


def call_model(key: str, model: str, prompt: str) -> str:
    body = json.dumps({
        "model": model,
        "input": prompt,
        "reasoning": {"effort": "medium"},
    }).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses", data=body,
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.loads(r.read())
    chunks = []
    for item in data.get("output", []):
        for c in item.get("content", []) or []:
            if c.get("type") in ("output_text", "text") and c.get("text"):
                chunks.append(c["text"])
    return "\n".join(chunks), data.get("model", model), data.get("usage", {})


def first_adjudication(sites):
    """Re-derive the FIRST adjudication from the committed allowlist, so the
    comparison uses the rule as shipped rather than a remembered verdict."""
    sys.path.insert(0, str(HERE))
    import adjudicate_ours as A  # noqa: E402
    return {n: ("R" if A.is_intentional(h) else "I") for n, h in sites}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-5")
    ap.add_argument("--out", default=str(HERE / "f2_model_result.json"))
    args = ap.parse_args()

    key = load_key()
    if not key:
        print("no OPENAI_API_KEY (env or backend/.env)")
        return 2

    sites = packet_sites()
    listing = "\n".join(f"{n}. {h}" for n, h in sites)
    prompt = f"{RUBRIC}\n\nHostnames:\n{listing}\n"

    print(f"F2 second adjudication: {len(sites)} sites, model={args.model}")
    try:
        text, served_model, usage = call_model(key, args.model, prompt)
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read()[:400].decode('utf-8', 'replace')}")
        return 3

    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        print("no JSON in response:\n", text[:600])
        return 4
    parsed = json.loads(m.group(0))
    second = {v["n"]: v["verdict"].strip().upper()[:1] for v in parsed["verdicts"]}

    first = first_adjudication(sites)
    common = sorted(set(first) & set(second))
    agree = [n for n in common if first[n] == second[n]]
    raw = len(agree) / len(common) if common else 0.0

    # Cohen's kappa over the R/I labels present.
    labels = sorted({first[n] for n in common} | {second[n] for n in common})
    po = raw
    pe = sum((sum(1 for n in common if first[n] == L) / len(common)) *
             (sum(1 for n in common if second[n] == L) / len(common))
             for L in labels)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0

    disagreements = [{"n": n, "host": dict(sites)[n],
                      "first": first[n], "second": second[n]}
                     for n in common if first[n] != second[n]]

    print(f"\nserved model      : {served_model}")
    print(f"scored            : {len(common)}/{len(sites)}")
    print(f"raw agreement     : {raw*100:.1f}%   (F2 floor: 80%)")
    print(f"Cohen's kappa     : {kappa:.3f}")
    print(f"F2               : {'PASSES' if raw >= 0.80 else 'TRIPPED'}"
          f"  (model-vs-author; a human adjudication is still owed)")
    if disagreements:
        print(f"\ndisagreements ({len(disagreements)}):")
        for d in disagreements:
            print(f"   {d['host']:46s} author={d['first']}  model={d['second']}")

    pathlib.Path(args.out).write_text(json.dumps({
        "model_requested": args.model, "model_served": served_model,
        "usage": usage, "n_scored": len(common),
        "raw_agreement": raw, "cohens_kappa": kappa,
        "f2_floor": 0.80, "passes": raw >= 0.80,
        "caveat": "Model second adjudicator, NOT a human. Tests whether the "
                  "rubric is determinate, not whether it is correct. The "
                  "pre-registered human F2 remains outstanding.",
        "disagreements": disagreements,
        "verdicts": {str(n): {"host": dict(sites)[n], "author": first[n],
                              "model": second.get(n)} for n in common},
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
