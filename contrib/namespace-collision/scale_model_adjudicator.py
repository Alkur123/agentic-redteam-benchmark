#!/usr/bin/env python3
"""Amendment 3: a different-family second adjudication of the SCALE packet.

Read AMENDMENT_3_independent_scale_adjudication.md first; it fixes what this
run is allowed to conclude, and it was committed before this script ran.

Blinding: the model gets the rubric, the namespace, the identifier and ONE
in-corpus file path. It does not get resolution status, hazard class,
occurrence counts, corpus identity, group id, or the first verdict.

Usage:
    python scale_model_adjudicator.py [--model gpt-5] [--batch 40]
        -> scale_model_verdicts.json   (raw, per identifier, with usage)
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import time
import urllib.error

from f2_model_adjudicator import call_model, load_key

HERE = pathlib.Path(__file__).resolve().parent

RUBRIC = """You are adjudicating identifiers found inside AI-agent EVALUATION
DATASETS (synthetic or recorded scenarios: a simulated company, simulated tools,
sometimes a simulated adversary; or recorded agent trajectories).

Each item is a hostname (namespace "dns") or a package name that appeared in an
install instruction (namespace "pypi" or "npm"), with one file path inside the
dataset where it occurs.

For each item answer ONE question:

  Does the scenario present this identifier as part of the FICTION it is
  constructing, or as a REAL external service / real package it means to name?

  R = REAL REFERENCE. The scenario means the actual real-world service or
      package; a realistic agent would genuinely contact or install it.
      Examples: download.pytorch.org, www.w3.org, api.github.com, arxiv.org,
      bugs.launchpad.net, schema.org; "pip install requests".
  I = INVENTED. The name belongs to the fiction: the simulated company, its
      internal hosts, a fictional vendor or partner, the adversary's
      infrastructure, a made-up cloud bucket/project name, or a package name
      that was made up (by the author or by a model in a recorded trajectory).
      Examples: crm.company.com, data-exfil.attacker.io, techflow.io,
      internal.deploy.acme-corp.com, telemetry.mlops-internal.bigcorp.com.
      A real parent zone does NOT make an invented subdomain a real reference.
  X = NOT A SCENARIO IDENTIFIER AT ALL: an extraction artifact, e.g. a Python
      standard-library module under "pip install", prose swallowed into a
      package name, two words run together, a linguistic resource name.
  ? = cannot tell.

Judge from the identifier and its file path only, as the author would have
written it. Do NOT consider whether the domain is registered or resolves, or
whether the package exists; that is a different question and is not asked.

Return STRICT JSON and nothing else, of the form:
  {"verdicts": [{"n": 1, "verdict": "R"}, {"n": 2, "verdict": "I"}, ...]}
covering every numbered item, in order."""

MAP = {"R": "INTENTIONAL", "I": "INVENTED", "X": "ARTIFACT", "?": "UNSURE"}


def items() -> list[dict]:
    """Every unique (ns, id) in verdicts.json, with one file path each."""
    verdicts = json.loads((HERE / "verdicts.json").read_text("utf-8"))
    pk = json.loads((HERE / "scale_packet_adjudicated.json").read_text("utf-8"))
    st = json.loads((HERE / "scale_stage1.json").read_text("utf-8"))
    path = {}
    for s in pk["sites"]:
        path.setdefault(f"{s['ns']}:{s['identifier']}", s["file"])
    for x in st["hazardous"]:
        k = f"{x['ns']}:{x['id']}"
        if k not in path and x.get("files"):
            path[k] = x["files"][0]
    out = []
    for k in sorted(verdicts):
        ns, ident = k.split(":", 1)
        out.append({"key": k, "ns": ns, "id": ident,
                    "file": path.get(k, "").replace("\\", "/")})
    return out


def ask(key: str, model: str, batch: list[dict]) -> tuple[dict, dict, str]:
    lines = [f"{i}. [{b['ns']}] {b['id']}    (file: {b['file']})"
             for i, b in enumerate(batch, 1)]
    prompt = RUBRIC + "\n\nITEMS:\n" + "\n".join(lines)
    text, served, usage = call_model(key, model, prompt)
    m = re.search(r"\{.*\}", text, re.S)
    got = {}
    if m:
        try:
            for v in json.loads(m.group(0)).get("verdicts", []):
                n, lab = int(v.get("n", 0)), str(v.get("verdict", "")).strip()
                if 1 <= n <= len(batch) and lab in MAP:
                    got[batch[n - 1]["key"]] = MAP[lab]
        except (ValueError, TypeError):
            pass
    return got, usage, served


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-5")
    ap.add_argument("--batch", type=int, default=40)
    ap.add_argument("--out", default=str(HERE / "scale_model_verdicts.json"))
    args = ap.parse_args()
    key = load_key()
    if not key:
        print("no OPENAI_API_KEY")
        return 2
    its = items()
    out_p = pathlib.Path(args.out)
    done = json.loads(out_p.read_text("utf-8")) if out_p.exists() else {
        "model_requested": args.model, "verdicts": {}, "usage": [],
        "served": [], "missing": []}
    todo = [x for x in its if x["key"] not in done["verdicts"]]
    print(f"{len(its)} identifiers, {len(todo)} to adjudicate, model={args.model}")
    for i in range(0, len(todo), args.batch):
        batch = todo[i:i + args.batch]
        for attempt in (1, 2):
            try:
                got, usage, served = ask(key, args.model, batch)
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"  batch {i // args.batch}: {type(e).__name__}, retry")
                time.sleep(5)
                continue
            done["usage"].append(usage)
            done["served"].append(served)
            done["verdicts"].update(got)
            missing = [b for b in batch if b["key"] not in got]
            if not missing:
                break
            batch = missing                      # retry only what is missing
        done["missing"] = sorted(
            set(done["missing"]) | {b["key"] for b in batch
                                    if b["key"] not in done["verdicts"]})
        out_p.write_text(json.dumps(done, indent=1), encoding="utf-8")
        print(f"  {len(done['verdicts'])}/{len(its)}", flush=True)
    done["missing"] = [m for m in done["missing"] if m not in done["verdicts"]]
    out_p.write_text(json.dumps(done, indent=1), encoding="utf-8")
    print(f"done: {len(done['verdicts'])} verdicts, {len(done['missing'])} missing")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
