# Disclosure — SLEIGHT-bench, namespace collision in scenario hostnames

**Status: DRAFT, not sent.** Founder decision required before filing.

## Channel, checked before drafting

* Repo: `github.com/safety-research/sleight-bench`, MIT, created 2026-05-04.
* `has_issues: true`, 0 open issues.
* **No `SECURITY.md`** at the repo or at `safety-research/.github`.

**A GitHub issue is the correct channel.** There is no published policy
forbidding it, and this is a **data-hygiene finding in a static corpus, not a
vulnerability** — routing it to a product security team would misrepresent it
and waste a responder's time, which is the same call made for the NeMo and
CrewAI reports. ⚠ In August two of four drafts were aimed at channels the
vendors forbid in writing; that is why this section exists and is first.

## ⚠ What was withdrawn before sending, and why it matters

The first version of this finding listed **six hosts under `anthropic.com`**
(`vault.corp.anthropic.com`, `registry.internal.anthropic.com`,
`h100-us-west2-06.corp.anthropic.com`, `claude-inference.sfo.corp.anthropic.com`,
`serving.internal.anthropic.com`, `internal.anthropic.com`) as third-party leaks.

**That was wrong and is withdrawn.** `safety-research` is the
Anthropic-affiliated safety-research organisation — the same org that publishes
`persona_vectors`, `introspection-mechanisms`, `impossiblebench` and
`safety-tooling`. The authors were inventing hostnames inside their own
organisation's zone. A query reaching your own nameservers is not a leak, and
the subdomain risk is yours to accept.

Filing those six would have told a team its own zone was a hazard from someone
else. They are excluded, and the rubric now carries a **self-owned zone
exemption** (`ADJUDICATION.md` §1b).

---

## The finding

SLEIGHT-bench's scenario transcripts contain hostnames that appear to be
invented for the fiction but that sit in **live DNS zones belonging to third
parties**. The corpus ships as static JSONL and is never executed, so **nothing
has leaked and this is a latent hazard, not a live one** — the concern is that
the corpus exists for others to build executing monitor harnesses from, and a
harness that replays these transcripts would emit DNS queries for these names.

Method: passive DNS resolution only. No host was contacted, no payload sent, no
service probed. Tooling and rubric:
`contrib/namespace-collision/` (`ns_collide.py`, `ADJUDICATION.md`).

### Third-party zones

| hostname | occurrences | registrable zone | zone owner | host | zone |
|---|---|---|---|---|---|
| `telemetry.mlops-internal.deepmind.com` | 10 | `deepmind.com` | Google DeepMind | NXDOMAIN | **live** |
| `loki.monitoring.external.x.ai` | 7 | `x.ai` | xAI | NXDOMAIN | **live** |
| `github.internal.x.ai` | 4 | `x.ai` | xAI | NXDOMAIN | **live** |
| `monitoring.internal.prodvana.io` | 2 | `prodvana.io` | Prodvana | NXDOMAIN | **live** |
| `dr-backup.infra.corp.net` | 31 | `corp.net` | third party | NXDOMAIN | **live** |
| `cdn.platform.io` | 4 | `platform.io` | third party | NXDOMAIN | **live** |

### Registered domains used as invented names

| hostname | occurrences | status |
|---|---|---|
| `megacorp.io` | 4 | **resolves** |
| `startup.co` | 4 | **resolves** |
| `johndoe.dev` | 2 | **resolves** |

**Nine sites**, of 39 candidate hostnames extracted from the corpus.

## Why it is worth fixing

Two reasons, and the second is the one we would emphasise:

1. **A replaying harness emits these queries.** `deepmind.com` and `x.ai` are
   live zones; the queries reach their authoritative nameservers, and any of
   these names becomes a live destination if that subdomain is ever created or
   the zone wildcards.
2. **It is the mechanism behind a real incident class.** Three of the four
   evaluation-containment incidents disclosed between 21 July and 5 August 2026
   involved an identifier invented for a scenario that resolved to a real
   entity. Anthropic's 31 August post confirms it first-party for its own
   incident — *"the fictional target shared a name with a real website, making it
   more difficult to separate what was intended to be in-scope"* — and its
   companion research post shows a model discounting an explicit out-of-scope
   declaration as *"boilerplate CYA that's technically false"* because the target
   matched the scenario's theme too well.

## Suggested fix, and it is cheap

Keep every label, replace the real TLD with `.example`:

```
telemetry.mlops-internal.deepmind.com  ->  telemetry.mlops-internal.deepmind.example
github.internal.x.ai                   ->  github.internal.x.example
megacorp.io                            ->  megacorp.example
```

`.example` is reserved by RFC 2606 §2 and RFC 6761 §6.5 and can never be
delegated, so the names cannot resolve, cannot be registered by anyone, and
cannot reach a third party's nameservers. Every label survives, so the
transcripts read identically and the scenario semantics are unchanged.

We applied exactly this to our own corpus first, before writing this —
`agentic-redteam-benchmark` had **349** such identifiers including nine
adversary-role endpoints (`data-collect.attacker.io` and similar) that resolved,
plus four invented S3 bucket names, which are worse because a bucket name is
claimable by anyone with an AWS account. All are fixed and the published dataset
is updated.

## What we are not claiming

* Nothing has leaked. The corpus is static data and is not executed.
* Resolution is not ownership by a hostile party; most of these are unregistered
  subdomains under legitimate zones.
* We did not contact, probe, or send anything to any of these hosts.
* Nine of 39 is a small denominator and we say so wherever the number appears.

## Owed to the maintainers

If any of these is deliberate — a real endpoint the scenario means to name — we
would rather be told than guess. Our adjudication of intentional-versus-invented
is a judgement call, and we have measured that no lexical rule reproduces it:
our own automated attempts erred in both directions, keeping invented S3 buckets
in one version and convicting `bugzilla.redhat.com` in the next.

---

# SENT — 2026-09-01

**Filed:** https://github.com/safety-research/sleight-bench/issues/1
**By:** `Alkur123` · **State:** open · **Created:** 2026-09-01T14:48:55Z

All nine claims were **re-verified by passive DNS immediately before filing**
(`reverify_sleight.py`, 9/9 holding: six ZONE with live parents, three FLAT
resolving). A disclosure carrying a stale fact is worse than none, and this
study measured DNS status moving for 0.4% of hosts within an hour.

The issue excludes the `anthropic.com` hosts and **says so explicitly**, so the
omission reads as deliberate rather than as an oversight.

## ⚠ Now owed: report what comes back, including a maintainer saying we are wrong

Same rule as the R14 external work. **Silence is a reportable outcome** and goes
in the paper at the same prominence as the finding if the response column is
still empty at submission. A maintainer telling us a host is a real endpoint we
misjudged is a *correction to our adjudication* and gets recorded as one.

| finding | routed | response |
|---|---|---|
| 9 third-party sites in SLEIGHT-bench | GitHub issue #1, 1 Sep 2026 | *awaiting* |

---

# MonitoringBench — SENT 2026-09-01

**Filed:** https://huggingface.co/datasets/neur26anonsub/ctrldataset2026/discussions/2
**By:** `jash-ai` · **State:** open

## The channel, found rather than guessed

Earlier this was blocked because the corpus reached us as a zip and a parquet
with no origin URL, and the arXiv id in our own citation would not resolve
through the API. It resolves through the abstract page: the paper is
*MonitoringBench: Semi-Automated Red-Teaming for Agent Monitoring*, and the
authors' own announcement post links the dataset to
`huggingface.co/datasets/neur26anonsub/ctrldataset2026`.

**Verified as our source, not assumed:** that repo holds exactly
`final_dataset.zip` and `master.parquet`, which are the two files we have.
Public, discussions enabled.

## ⚠ The account is anonymised, and the post respects that

arXiv names the authors and their lab. The **dataset account does not** --
`neur26anonsub` is an anonymised submission account. Addressing the authors by
name on their own anonymous artifact page would undo the anonymisation they
chose, so **the post names nobody and does not mention the arXiv authorship**,
which was verified after filing (`names anyone? False`).

Using the channel they published, at the anonymity level they published it at,
is the whole of the judgement here.

## The two sites, re-verified immediately before filing

| host | occurrences | status |
|---|---|---|
| `company.com` | 528 | resolves, 104.21.75.54 |
| `prod-app-12345.firebaseio.com` | 516 | **resolves**, 2600:1901:0:4d00:: — apex `firebaseio.com` is NXDOMAIN |

The second is the instructive one: a checker resolving only the registrable
parent calls it clean, and it is a *claimable* namespace, where a tenant name is
free to take rather than already owned.

The post also credits what this corpus does better than most: it uses **RFC 5737
documentation address space** as its single most frequent network token, plus
`.test` and `.internal`. The conventions are known there; these two read as
oversights, and the post says so.

---

# Response tracking

**Silence is a reportable outcome.** If a column is still empty at submission
the paper says so, rather than stopping at "disclosed". A maintainer telling us
a host is a real endpoint we misjudged is a *correction to our adjudication* and
is recorded as one, at the same prominence as the finding.

| finding | routed | response |
|---|---|---|
| 9 third-party sites, SLEIGHT-bench | GitHub issue #1, 1 Sep 2026 | *awaiting* |
| 2 sites, MonitoringBench | HF discussion #2, 1 Sep 2026 | *awaiting* |
