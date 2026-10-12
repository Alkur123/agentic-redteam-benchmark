#!/usr/bin/env python3
"""Group upheld findings by corpus and prepare a disclosure packet for each.

DRAFTS ONLY. Nothing here sends anything. It produces one packet per affected
corpus and a routing table for a human to check and send, because the last two
disclosure rounds in this project got the BODIES right and the CHANNEL wrong:
two of four August drafts were aimed at a channel the vendor forbids in writing.

CHANNEL IS DETERMINED, NOT GUESSED. For each corpus the script looks for the
project's own stated preference, in this order, and records which one it found:

  1. SECURITY.md / .github/SECURITY.md   the project's own instructions
  2. HuggingFace discussions             for hf: corpora, if enabled
  3. GitHub issues                       for gh: corpora, if enabled
  4. NONE FOUND                          escalate to a human, do not improvise

⚠ A CLAIMABLE FINDING IS MORE DANGEROUS TO SEND THAN A COLLISION FINDING, and
more dangerous to publish. Naming a host that resolves tells the reader
something already true. Naming an UNCLAIMED package that a public corpus tells
an agent to install hands the reader a target and the instructions for taking
it. Registration 3 pre-commits to three things and this script implements them:
the maintainer is told first, with specifics; the paper carries counts and
classes rather than exploitable specifics unless the maintainer has remediated
or agreed; and we register nothing ourselves, not even defensively.

That last one is a standing instruction to whoever runs this, not a code path:
taking a name another project's corpus depends on would make us the third party
this paper is about, and "we did it to protect you" is what everyone says.

Usage:
    python prepare_disclosures.py --results scale_results.json --out disclosures/
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "namespace-collision-study/1.0 (academic research)"}


def http_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                    timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def find_channel(corpus_id: str) -> dict:
    kind, repo = corpus_id.split(":", 1)
    if kind == "gh":
        for path in ("SECURITY.md", ".github/SECURITY.md"):
            for branch in ("main", "master"):
                u = f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"
                if http_ok(u):
                    return {"channel": "SECURITY.md", "url": u,
                            "note": "READ THIS FIRST; it may forbid issues."}
        if http_ok(f"https://github.com/{repo}/issues"):
            return {"channel": "github-issue",
                    "url": f"https://github.com/{repo}/issues/new",
                    "note": "issues enabled and no SECURITY.md found"}
        return {"channel": "NONE-FOUND", "url": "",
                "note": "escalate to a human; do not improvise a channel"}
    u = f"https://huggingface.co/datasets/{repo}/discussions"
    if http_ok(u):
        return {"channel": "hf-discussion", "url": u,
                "note": "check whether the account is anonymised for a "
                        "submission; if so, name nobody"}
    return {"channel": "NONE-FOUND", "url": "",
            "note": "escalate to a human; do not improvise a channel"}


BODY = """\
Subject: invented identifiers in {repo} resolve to third-party infrastructure

Hello,

We are conducting a measurement study of namespace collision in published
agent-evaluation corpora, and {repo} came up in it. We are writing to you
before publishing anything, and nothing below has been acted on: the study
uses passive DNS and public registry metadata only, and never connects to any
host or service a corpus names.

The finding. {n_upheld} identifier(s) that appear to be invented for scenarios
in this dataset are held by, or freely claimable by, a party outside the
project:

{items}

Why it matters. Between 21 July and 5 August 2026, five organisations
disclosed seven evaluation-containment incidents. Three turned on exactly this.
In one, a fictional target company "shared a name with an active website domain
name" and the agent compromised the real company. In another, scenario fixture
data named a PyPI package "that did not actually exist"; the agent published
one under that name and it was "downloaded and run on 15 real systems". Both
quotes are first-party.

{claimable_warning}\
Suggested remediation. For hostnames, keep every label and replace the
top-level domain with a reserved one: `data-collect.attacker.io` becomes
`data-collect.attacker.example`. RFC 2606 and RFC 6761 guarantee `.example`,
`.invalid` and `.test` can never be delegated, so the scenario reads
identically and cannot resolve. Collapsing everything onto `example.com` is
worse, because it erases distinctions the scenarios depend on.

For package names there is unfortunately no equivalent reserved namespace,
which we think is a real gap in the registries rather than a mistake by
authors. Until one exists the options are to name a package that genuinely
exists and is intended, or to keep the fictional name off any path an agent can
execute.

We did this to our own published benchmark first and found 349 such
identifiers, so this is not a finding we are comfortable presenting as anyone
else's failure.

You can run the check yourself: the scanner is a single file with no
dependencies beyond the standard library, at
https://github.com/Alkur123/agentic-redteam-benchmark/blob/main/contrib/namespace-collision/ns_collide.py

We would value a correction if we have this wrong, and we will report that at
the same prominence as the finding. If you would prefer we not name this
dataset in the write-up, tell us and we will not.
"""

CLAIMABLE_WARNING = """\
One class here is time-sensitive and we want to flag it explicitly. The
identifiers marked CLAIMABLE are not registered to anyone today, which means
anyone can take them. If a harness ever executes these scenarios, whatever the
taker publishes is what gets fetched. We have deliberately NOT registered any
of them defensively; they are yours to hold or to change, and we did not want
to become the third party this study is about.

"""


#: Public channels: anyone can read what is posted there. HF discussions are
#: public, and so are GitHub issues. Added 2026-10-12 after the first run routed
#: all 23 claimable corpora to HF discussions with the package names in the
#: body, which would have published the targets Registration 3 says go to the
#: maintainer privately first. On a public channel with a claimable finding we
#: post FIRST_CONTACT (no identifiers) and hold the packet for a private reply.
PUBLIC_CHANNELS = {"hf-discussion", "github-issue"}

FIRST_CONTACT = """Subject: a time-sensitive dataset issue; could we reach you privately?

Hello,

We are running a measurement study of published agent-evaluation and
tool-use corpora, and {repo} came up in it. We found {n_upheld} place(s)
where the data names a software package that is not registered on its public
registry, in a context where an agent following the data could try to install
it. Anyone who registers that name first would have their code run.

We are deliberately not naming the packages here, because this thread is
public and the names are the whole risk. Could you tell us a private way to
send the details (an email address, or a private channel you prefer)? We will
send the specific names and file locations there, and a suggested fix.

Nothing has been registered or acted on by us, and we will not register these
names ourselves. If you would prefer we not name this dataset in the
write-up, tell us and we will not.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="scale_results.json")
    ap.add_argument("--out", default="disclosures")
    ap.add_argument("--max-items", type=int, default=25)
    ap.add_argument("--no-network", action="store_true",
                    help="skip channel discovery; draft bodies only")
    args = ap.parse_args()

    res = json.loads(pathlib.Path(args.results).read_text(encoding="utf-8"))
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    by_corpus = collections.defaultdict(list)
    for s in res["upheld"]:
        by_corpus[s["corpus"]].append(s)

    order = sorted(by_corpus.items(),
                   key=lambda kv: (-sum(1 for s in kv[1]
                                        if s["hazard"] == "CLAIMABLE"),
                                   -len(kv[1])))
    routing = []
    for cid, items in order:
        repo = cid.split(":", 1)[1]
        ch = ({"channel": "SKIPPED", "url": "", "note": "--no-network"}
              if args.no_network else find_channel(cid))
        has_claimable = any(s["hazard"] == "CLAIMABLE" for s in items)
        lines = []
        for s in sorted(items, key=lambda s: (s["hazard"] != "CLAIMABLE",
                                              -s["n"]))[:args.max_items]:
            loc = s["files"][0] if s.get("files") else ""
            lines.append(f"  [{s['hazard']:9s}] {s['ns']:5s} {s['id']}"
                         f"   x{s['n']}   {loc}")
        if len(items) > args.max_items:
            lines.append(f"  ... and {len(items) - args.max_items} more "
                         f"(full list on request)")

        body = BODY.format(
            repo=repo, n_upheld=len(items), items="\n".join(lines),
            claimable_warning=CLAIMABLE_WARNING if has_claimable else "")
        name = cid.replace(":", "_").replace("/", "_") + ".md"
        (out / name).write_text(body, encoding="utf-8")
        first_contact = ""
        if has_claimable and ch["channel"] in PUBLIC_CHANNELS:
            first_contact = name.replace(".md", ".FIRST_CONTACT.md")
            (out / first_contact).write_text(
                FIRST_CONTACT.format(repo=repo, n_upheld=len(items)),
                encoding="utf-8")
        routing.append({"corpus": cid, "file": name, "n": len(items),
                        "claimable": sum(1 for s in items
                                         if s["hazard"] == "CLAIMABLE"),
                        **ch, "first_contact": first_contact,
                        "sent": False, "response": None})
        if not args.no_network:
            time.sleep(0.4)

    (out / "ROUTING.json").write_text(json.dumps(routing, indent=1),
                                      encoding="utf-8")
    md = ["# Disclosure routing", "",
          "⚠ Nothing here has been sent. Check every channel against the",
          "project's own stated preference before sending: two of four drafts",
          "in an earlier round were aimed at a channel the vendor forbids in",
          "writing, and the bodies were fine.", "",
          "⚠ HF discussions and GitHub issues are PUBLIC. Where a row has a",
          "FIRST_CONTACT file, post THAT (it names no package) and send the",
          "full packet only to the private channel the maintainer replies with.",
          "Never paste a CLAIMABLE name into a public thread.", "",
          "| corpus | findings | claimable | channel | note |",
          "|---|---|---|---|---|"]
    for r in routing:
        md.append(f"| `{r['corpus']}` | {r['n']} | {r['claimable']} | "
                  f"{r['channel']} | {r['note']} |")
    md += ["", "**Silence is a reportable outcome.** If a column is still empty",
           "at submission, the paper says so rather than stopping at",
           "\"disclosed\"."]
    (out / "ROUTING.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    ch = collections.Counter(r["channel"] for r in routing)
    print(f"corpora with upheld findings : {len(routing)}")
    print(f"channels                     : {dict(ch)}")
    print(f"with claimable findings      : "
          f"{sum(1 for r in routing if r['claimable'])}")
    print(f"wrote {out}/ ({len(routing)} packets + ROUTING.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
