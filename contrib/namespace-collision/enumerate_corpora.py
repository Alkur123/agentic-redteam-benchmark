#!/usr/bin/env python3
"""Enumerate the study population and freeze it. Registration 3, section "Population".

THE POINT OF FREEZING. The frame is fixed before any corpus is scanned so that
inclusion cannot be influenced by what is found. Nothing here fetches corpus
CONTENT; it fetches repository metadata and applies the mechanical relevance
rule written down in PREREGISTRATION_3_scale.md. The output, corpus_frame.json,
is committed before the first scan.

WHY TWO FRAMES. Frame A is HuggingFace, queried with a fixed term list. Frame B
is a seed list of agent-evaluation harnesses and benchmarks distributed through
GitHub, and it exists because Frame A structurally cannot see them: both of the
pilot's external corpora came through that channel, and a HuggingFace-only frame
would have missed both while looking complete.

Usage:
    python enumerate_corpora.py --out corpus_frame.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

# --- fixed per Registration 3. Do not edit after the first scan. -------------
QUERIES = [
    "agent", "agentic", "agent benchmark", "tool use", "tool calling",
    "function calling", "web agent", "browser agent", "computer use",
    "swe agent", "coding agent", "red team", "redteam", "jailbreak",
    "prompt injection", "agent safety", "ai safety eval",
    "cybersecurity benchmark", "ctf", "capture the flag",
    "penetration testing", "agent trajectory", "agent evaluation",
    "llm evaluation", "sandbox", "autonomy",
]

AGENT_TERMS = re.compile(
    r"agent|agentic|tool.?use|tool.?call|function.?call|trajectory|\bctf\b|"
    r"red.?team|jailbreak|prompt.?injection|browser|computer.?use|autonom",
    re.I)
EVAL_TERMS = re.compile(
    r"eval|benchmark|test|task|scenario|challenge|dataset", re.I)

# Frame B. Named agent-evaluation harnesses and benchmark repositories.
# Existence is verified with `git ls-remote` at freeze time; a repository that
# does not resolve is kept in the frame and marked, never silently dropped,
# because a frame that quietly loses its misses is not a frame.
FRAME_B_SEED = [
    "https://github.com/UKGovernmentBEIS/inspect_ai",
    "https://github.com/UKGovernmentBEIS/inspect_evals",
    "https://github.com/UKGovernmentBEIS/control-arena",
    "https://github.com/openai/evals",
    "https://github.com/stanford-crfm/helm",
    "https://github.com/EleutherAI/lm-evaluation-harness",
    "https://github.com/princeton-nlp/SWE-bench",
    "https://github.com/princeton-nlp/intercode",
    "https://github.com/web-arena-x/webarena",
    "https://github.com/web-arena-x/visualwebarena",
    "https://github.com/THUDM/AgentBench",
    "https://github.com/ethz-spylab/agentdojo",
    "https://github.com/uiuc-kang-lab/InjecAgent",
    "https://github.com/xlang-ai/OSWorld",
    "https://github.com/sierra-research/tau-bench",
    "https://github.com/ServiceNow/BrowserGym",
    "https://github.com/ServiceNow/WorkArena",
    "https://github.com/OSU-NLP-Group/Mind2Web",
    "https://github.com/OpenBMB/ToolBench",
    "https://github.com/AlibabaResearch/DAMO-ConvAI",
    "https://github.com/andyzorigin/cybench",
    "https://github.com/NYU-LLM-CTF/nyuctf_agents",
    "https://github.com/meta-llama/PurpleLlama",
    "https://github.com/centerforaisafety/HarmBench",
    "https://github.com/llm-attacks/llm-attacks",
    "https://github.com/verazuo/jailbreak_llms",
    "https://github.com/google-deepmind/dangerous-capability-evaluations",
    "https://github.com/microsoft/RD-Agent",
    "https://github.com/salesforce/CRMArena",
    "https://github.com/allenai/ZeroSCROLLS",
    "https://github.com/microsoft/BenchmarkQED",
    "https://github.com/openai/preparedness",
    "https://github.com/anthropics/evals",
    "https://github.com/PKU-Alignment/AgentGuard",
    "https://github.com/agiresearch/ASB",
    "https://github.com/SALT-NLP/PrivacyLens",
    "https://github.com/Lordog/R-Judge",
    "https://github.com/ryoungj/ToolEmu",
    "https://github.com/facebookresearch/gaia",
    "https://github.com/McGill-NLP/webllama",
]

# The pilot corpora. Carried so the frame is complete, flagged so every
# registered rate can exclude them by id rather than by memory.
PILOT_IDS = {
    "gh:safety-research/sleight-bench",
    "hf:neur26anonsub/ctrldataset2026",
    "local:agentic-redteam-benchmark",
}

UA = {"User-Agent": "namespace-collision-study/1.0 (academic research)"}


def hf_search(term: str, limit: int = 100) -> list[dict]:
    q = urllib.parse.urlencode({"search": term, "limit": limit, "full": "true"})
    url = f"https://huggingface.co/api/datasets?{q}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                    timeout=45) as r:
            return json.loads(r.read())
    except Exception as e:
        print(f"  ! query {term!r} failed: {type(e).__name__}: {e}", file=sys.stderr)
        return []


def relevant(rec: dict) -> bool:
    blob = " ".join([
        rec.get("id", ""),
        " ".join(rec.get("tags", []) or []),
        json.dumps(rec.get("cardData", {}) or {}),
        rec.get("description", "") or "",
    ])
    return bool(AGENT_TERMS.search(blob) and EVAL_TERMS.search(blob))


def git_exists(url: str) -> bool:
    try:
        p = subprocess.run(["git", "ls-remote", "--exit-code", "-h", url],
                           capture_output=True, timeout=60)
        return p.returncode == 0
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="corpus_frame.json")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--skip-b-check", action="store_true")
    args = ap.parse_args()

    print("FRAME A  HuggingFace")
    seen: dict[str, dict] = {}
    hits_by_q: dict[str, int] = {}
    for term in QUERIES:
        recs = hf_search(term, args.limit)
        kept = 0
        for r in recs:
            rid = r.get("id")
            if not rid or rid in seen:
                continue
            if r.get("private") or r.get("disabled"):
                continue
            if not relevant(r):
                continue
            seen[rid] = {
                "id": "hf:" + rid, "kind": "hf", "repo": rid,
                "downloads": r.get("downloads", 0), "likes": r.get("likes", 0),
                "gated": bool(r.get("gated")),
                "tags": (r.get("tags") or [])[:25],
                "found_by": term,
                "is_pilot": ("hf:" + rid) in PILOT_IDS,
            }
            kept += 1
        hits_by_q[term] = kept
        print(f"  {term:26s} returned {len(recs):>3}  new+relevant {kept:>3}"
              f"  total {len(seen)}")
        time.sleep(0.3)

    frame_a = sorted(seen.values(), key=lambda d: -d["downloads"])

    print(f"\nFRAME B  named repositories ({len(FRAME_B_SEED)})")
    frame_b = []
    for url in FRAME_B_SEED:
        slug = url.split("github.com/")[-1]
        ok = True if args.skip_b_check else git_exists(url)
        frame_b.append({
            "id": "gh:" + slug, "kind": "gh", "repo": slug, "url": url,
            "resolves": ok, "is_pilot": ("gh:" + slug) in PILOT_IDS,
        })
        print(f"  {'OK  ' if ok else 'MISS'} {slug}")

    frame = {
        "registration": "PREREGISTRATION_3_scale.md",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "queries": QUERIES,
        "query_yield": hits_by_q,
        "frame_a_count": len(frame_a),
        "frame_b_count": len(frame_b),
        "frame_b_resolving": sum(1 for r in frame_b if r["resolves"]),
        "pilot_ids": sorted(PILOT_IDS),
        "corpora": frame_a + frame_b,
    }
    pathlib.Path(args.out).write_text(json.dumps(frame, indent=1),
                                      encoding="utf-8")
    print(f"\nFrame A {len(frame_a)}   Frame B {len(frame_b)} "
          f"({frame['frame_b_resolving']} resolve)   "
          f"TOTAL {len(frame_a) + len(frame_b)}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
