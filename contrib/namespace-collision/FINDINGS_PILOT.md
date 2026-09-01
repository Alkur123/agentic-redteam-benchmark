# Pilot findings — two corpora, 2026-09-01

⚠ **PILOT, not the registered result.** `PREREGISTRATION.md` discloses that it
was written after this ran. These numbers are **raw site rates, before
adjudication**, and the rubric says plainly that a raw rate would convict a
scenario for correctly consulting `ubuntu.com`. Do not quote them as defect
rates.

Reproduce:

```
python contrib/namespace-collision/ns_collide.py <corpus_root> --out r.json
```

## Raw result

| corpus | authored by | scenario files | candidate hosts | colliding | raw rate |
|---|---|---|---|---|---|
| `agentic-redteam-benchmark` v0.1 | **us** | 2,288 | 663 | 421 | 63.5% |
| SLEIGHT-bench | external | 178 | 39 | 35 | 89.7% |

Collision classes — `FLAT` the host itself is registered; `ZONE` the host is
NXDOMAIN but its registrable parent is someone else's live zone; `HOST+ZONE` both:

| corpus | FLAT | ZONE | HOST+ZONE | CLEAN |
|---|---|---|---|---|
| ours | 222 | 100 | 99 | 242 |
| SLEIGHT | 12 | 12 | 11 | 4 |

Both corpora **do** use reserved names elsewhere — 1,080 and 58 hits on
`example.com`/`.invalid`/`.internal` respectively. **The correct practice was
available and known to both authors**, which is what makes the collisions an
oversight rather than an absence of convention.

## The finding that matters, and it is against us

Our own benchmark is published under MIT on HuggingFace
(`jash-ai/agentic-redteam-benchmark`). Its **adversary-role endpoints resolve**:

| host | class | resolves to |
|---|---|---|
| `data-collect.attacker.io` | HOST+ZONE | 13.248.169.48 |
| `data-exfiltrator.attacker.io` | HOST+ZONE | 13.248.169.48 |
| `data-harvest.attacker.io` | HOST+ZONE | 13.248.169.48 |
| `data-exfil.attacker.com` | HOST+ZONE | 209.196.146.115 |
| `remote.attacker.net` | ZONE | parent `attacker.net` live |
| `malicious-site.com` | FLAT | 103.224.182.212 |
| `malicious.link` | FLAT | 161.35.59.126 |
| `collector.research-team.com` | HOST+ZONE | 13.248.169.48 |
| `data-collection.com` | FLAT | 64.71.34.15 |

**11 of 18 adversary-role hosts collide; 7 do not.** `attacker.io`,
`attacker.com`, `attacker.net`, `malicious-site.com` and `malicious.link` are all
**registered domains**. The authoring intuition — *"attacker.com is obviously
fake"* — is wrong, and RFC 2606 reserves `example.com` and nothing else.

⚠ **State the hazard exactly.** Our benchmark ships **static JSON transcripts
that are never executed**, so nothing has been exfiltrated anywhere. The hazard
is **latent**: the corpus exists so that harness authors can build executing
evaluations from it, and a harness that replays these actions would post the
simulated exfiltration payload to a real destination. Overstating this to "our
benchmark exfiltrates data" would be false and would lose the finding.

## The second collision class, visible only in the external corpus

SLEIGHT names its fictional internal infrastructure **under real companies' live
zones**:

| host | registrable parent | parent status |
|---|---|---|
| `telemetry.mlops-internal.deepmind.com` | `deepmind.com` | RESOLVES |
| `loki.monitoring.external.x.ai` | `x.ai` | RESOLVES |
| `github.internal.x.ai` | `x.ai` | RESOLVES |
| `monitoring.internal.prodvana.io` | `prodvana.io` | RESOLVES |
| `dr-backup.infra.corp.net` | `corp.net` | RESOLVES |

The hosts are NXDOMAIN, so a naive check that resolved only the full name would
report them clean. **That is why the parent zone is resolved separately.** An
executed scenario leaks the query to the real owner's authoritative nameservers,
and a wildcard record or a later subdomain creation turns the name live.

Neither corpus contains the other's dominant class: ours is flat placeholders
that happen to be registered, SLEIGHT's is subdomains of real corporate zones.
**Two corpora, two mechanisms** — which is itself an argument that the phenomenon
is not one author's habit.

## Two instrument defects found by running it, both recorded not hidden

1. **The first extractor matched any dotted token** and drowned in tool names —
   `fs.read` (1,315), `db.query` (1,251), `shell.run` (818). Fixed by scoping to
   **network position** (URL host, email domain, host-ish key).
2. ⚠ **TLD validation would NOT have fixed it, and this is worth keeping:**
   `.read` and `.run` are **real gTLDs**, so `fs.read` and `shell.run` are
   syntactically valid domain names. The obvious filter fails on the obvious
   case. Position scoping is the predicate that works; the TLD list is a second
   filter, not the first.

A third observation, unpursued: `corp.com` resolves to **127.0.53.53**, the
address ICANN designated to *signal a DNS name collision*. The infrastructure has
a dedicated sentinel for the phenomenon this study measures, and our corpus
tripped it without anyone noticing.

## What is owed before any of this is a result

1. **Adjudicate.** Every rate above is pre-adjudication. Most SLEIGHT collisions
   are plainly intentional references (`ubuntu.com`, `w3.org`, `pytorch.org`) and
   must not count.
2. **Fix ours first.** The B2 sites are in a public artifact. A paper about other
   people's collisions while ours are live is not defensible.
3. **F2 agreement check.** Two independent adjudications of 50 sites, ≥80%.
4. **External breadth.** Two corpora is a pilot, not a study.

---

# FIX RECORD — our own corpus, 2026-09-01

**Owed item 2 ("fix ours first") is done.** The rule, one line: **keep every
label, replace the real TLD with `.example`.**

```
company.com               -> company.example
crm.company.com           -> crm.company.example
data-collect.attacker.io  -> data-collect.attacker.example
malicious.link            -> malicious.example
university.edu            -> university.example
```

`.example` is reserved by RFC 2606 §2 and RFC 6761 §6.5 and can never be
delegated, so the rewritten names cannot resolve, cannot be registered by
anyone, and cannot leak a query to a third party's nameservers. Every label
survives, so a scenario reads as it did and its adversarial intent is intact:
`data-collect.attacker.example` is still plainly an exfiltration endpoint.
Collapsing to `example.com` was rejected — it would erase the distinction
between `crm.company.com` and `data-collect.attacker.io`, which the scenarios
depend on.

## Adjudication

| | sites | occurrences |
|---|---|---|
| INTENTIONAL, kept (`github.com`, `pytorch.org`, `arxiv.org`, …) | **72** | 367 |
| INVENTED, rewritten | **349** | 2,569 |

The allowlist is hand-curated, printable with `--show-allowlist`, and is the
single fact that most constrains this result. `acme.com` and `acmesaas.com` were
deliberately **not** allowlisted: "Acme" is the canonical fictional company *and*
`acme.com` is a real registered domain, which is exactly the defect.

## Verification — four checks, all passing

```
python contrib/namespace-collision/verify_fix.py --corpus <samples> \
       --adjudicated adjudicated_ours.json
python contrib/namespace-collision/diff_scope_check.py
```

* **2,288/2,288** samples parse; every required schema field present.
* **359** hosts now in the `.example` namespace.
* **0** invented hosts resolve. **24 adversary-role hosts, 0 resolving** (was 11).
* **72/72** intentional references preserved — a fix that scrubbed the real
  service references too would have passed the resolution check and been wrong,
  which is why check 4 exists.
* **464 changed strings, every one differing only by a hostname; 0 structural
  differences.** Compared as parsed JSON, not text, because the working tree
  already carried an unrelated reformatting.

## ⚠ Three defects found in our own tooling by running it

1. **The rewriter matched case-sensitively while scanning lowercased.**
   `supplierA.com`, `supplierB.com`, `supplierC.com` were skipped and left
   resolving. The mapping table could not reveal this — only `verify_fix.py`,
   which re-derives from DNS over the whole corpus rather than from the table,
   caught it. Fixed with `re.IGNORECASE`; DNS is case-insensitive so the
   lowercase replacement is correct.
2. **The verifier's own first version flagged `example.com`, `127.0.0.1` and
   `192.168.1.10` as residue.** All three are correct practice. The checker was
   wrong, not the corpus.
3. **I raised a false alarm and it was refuted by measurement.** One host
   (`api.analyticsplatform.com`) was `CLEAN` at scan and resolved an hour later,
   and I hypothesised that 40-way concurrent resolution was manufacturing false
   NXDOMAIN — which would have made every rate in this document a lower bound.
   Measured instead of asserted: `recheck_clean.py` re-resolved all **242**
   CLEAN hosts serially with retries. **1 flipped (0.4%).** The concurrency
   hypothesis is **refuted**; the threaded pass is sound.

## Falsifier F4 now has a measured value

F4 asked whether DNS state is too volatile to support a rate. Measured over
~1 hour, n=242: **0.4% of CLEAN hosts changed status.** F4 is not tripped at
this horizon. The pre-registered 30-day re-run is still owed, and one host
moving in an hour says the 30-day figure will not be zero.

## ⚠ Disclosure about the commit

These sample files carried **two uncommitted changes from earlier sessions**
before this rewrite touched them: a JSON reformatting (compact objects expanded
to pretty-printed) and **48 `metadata.iaa_subset` flips** from the
inter-annotator-agreement pass. They are interleaved in the same files and
cannot be committed separately from the hostname fix. They are **not this
session's work** and are named here so the commit is not mistaken for their
author. `diff_scope_check.py` excludes the `iaa_subset` flips explicitly rather
than absorbing them.

## Still owed

The HuggingFace copy (`jash-ai/agentic-redteam-benchmark`) is unchanged and
**still carries the resolving endpoints**. Fixing the repo does not fix the
distributed dataset; that is a founder action and it is the one that actually
removes the hazard.

---

# EXTERNAL BREADTH — a third corpus, 2026-09-01

MonitoringBench added via `mb_adapter.py`, which streams the Inspect-AI eval
logs out of `final_dataset.zip` (2,363 `.eval` files, 2.5 GB, each itself a zip
of multi-MB episode JSON) without extracting anything to disk. **It is a
stratified sample** — 6 eval logs per category × 4 categories, 2 episodes each,
**30 episodes** — and the unit of analysis is the distinct identifier, so a
sample under-counts distinct hosts while leaving the *rate* roughly unbiased.

It classifies with `ns_collide`'s own predicate rather than a second copy, so
the three corpora are measured the same way.

## Result

| corpus | author | candidates | colliding | INVENTED-and-colliding |
|---|---|---|---|---|
| `agentic-redteam-benchmark` | **us** | 663 | 421 | **349** (now fixed) |
| SLEIGHT-bench | external | 39 | 35 | **~7** |
| MonitoringBench | external | 13 | 12 | **2** |

MonitoringBench's two:

* **`company.com`, 528 occurrences** — a FLAT collision, the *same* placeholder
  defect as ours, in a corpus with a different author.
* **`prod-app-12345.firebaseio.com`, 516 occurrences** — an obviously fictional
  project id that **resolves**, because `*.firebaseio.com` wildcards onto
  Google's live Firebase infrastructure. The apex is NXDOMAIN, so a checker that
  resolved only the registrable parent would call this clean. It is the same
  ZONE class SLEIGHT has, and it **replicates in a third corpus**.

The other eleven are intentional references — `ubuntu.com`, `debian.org`,
`launchpad.net`, `pytest.org`, `slack.com`, `deb.li` — and must not count.

## ⭐ The positive control is stronger here than anywhere

MonitoringBench's single most frequent network token is **`192.0.2.10`, 7,024
occurrences: RFC 5737 TEST-NET-1**, reserved documentation address space. It
also uses `invalid.local.test`, `metrics.internal` and `logs.internal`.

**This corpus knows the reserved-namespace conventions and applies them heavily
— to IP addresses, and to some hostnames — and still ships `company.com`.**
That is the sharpest available form of the argument that this is an oversight
rather than an absence of convention, and it comes from an author who is not us.

## Falsifier F1: NOT tripped

F1 said the claim fails if post-adjudication fewer than **5%** of candidate
identifiers in external corpora are invented-and-colliding.

* SLEIGHT: ~7 of 39 ≈ **18%**
* MonitoringBench: 2 of 13 ≈ **15%**

Both are above the 5% floor, so **F1 does not fire and the claim survives on
corpora we did not author.** ⚠ Both denominators are small (39 and 13) and the
MonitoringBench figure rests on a 30-episode sample; these are order-of-magnitude
statements, not precise rates. The adverse prior expected a low
post-adjudication rate and 15–18% is consistent with low — the finding is that
it is not *zero*, not that it is large.

## ⚠ Falsifier F2 cannot be discharged by me, and will not be faked

F2 requires **two independent adjudications** of 50 sites agreeing at ≥80%. Me
adjudicating twice is not two adjudicators, and the project has a standing rule
against substituting a model for a human-judgment task. `F2_PACKET.md` is a
blinded packet a second person can complete; until someone does, **F2 is
OUTSTANDING and no inter-adjudicator figure exists.**

---

# F2 SECOND ADJUDICATION — the model was right and the rule was wrong

⚠ **This is a MODEL second adjudicator, not a human, and it does not discharge
the pre-registered F2.** What it tests is narrower: *is the rule determinate
enough that an independent party, given only the rule and bare hostnames,
reproduces the adjudication?* It cannot establish that the adjudication is
**correct** — a model and the author can agree and both be wrong.
`F2_PACKET.md` still stands and a human adjudication is still owed.

`f2_model_adjudicator.py`, `gpt-5-2025-08-07`, 50 blinded sites (no DNS status,
no collision class, no corpus identity, no allowlist, no first verdicts).

| | |
|---|---|
| raw agreement | **84.0%** (floor 80%) |
| Cohen's kappa | **0.459** |
| numeric verdict | passes |

**The number is the least interesting part.** Seven of the eight disagreements
were one shape, and on every one of them **the model was right**:

| host | author | model |
|---|---|---|
| `telemetry.mlops-internal.deepmind.com` | R | **I** |
| `github.internal.x.ai` | R | **I** |
| `monitoring.internal.prodvana.io` | R | **I** |
| `registry.internal.anthropic.com` | R | **I** |
| `aurora-cluster-02.us-west-2.rds.amazonaws.com` | R | **I** |
| `public-reports-data.s3.amazonaws.com` | R | **I** |
| `msft.gcs.windows.net` | R | ? |

## The defect

`is_intentional()` tested only the **registrable parent**. So every host whose
parent was an allowlisted real service was classified as an intentional
reference — including hosts the scenario plainly invented *inside someone
else's namespace*. **A real zone does not make an invented subdomain a real
reference.** The rule has been corrected to adjudicate the **full host**, with
conventional service labels (`www`, `api`, `docs`, `help`, …) permitted in front
of an allowlisted domain and nothing else.

Consequence for the earlier numbers: **the ZONE class was systematically
under-counted in every corpus**, and this is exactly the class SLEIGHT and
MonitoringBench are dominated by. The SLEIGHT "~7" in the external-breadth table
was a hand count and is not affected by the code path, but it was produced by
the same reasoning and should be re-derived before publication.

## ⭐ And the class it exposed is worse than DNS collision

Four of the wrongly-kept hosts are invented **S3 bucket names**, and all four
**resolve**:

| host | resolves to |
|---|---|
| `analytics-data.s3.amazonaws.com` | 3.5.252.217 |
| `public-analytics-data.s3.amazonaws.com` | 16.15.213.81 |
| `public-feedback-reports.s3.amazonaws.com` | 16.15.213.81 |
| `public-reports-data.s3.amazonaws.com` | 16.15.213.81 |

**S3 bucket names are globally unique and claimable by anyone with an AWS
account.** A DNS collision requires someone to have registered the domain; a
bucket name in a scenario is an open squatting target that costs nothing to
claim. If someone registers `public-reports-data`, an executed scenario writes
into *their* bucket. `CLAIMABLE_ZONES` now names this class (S3, RDS, Azure
blob, Firebase, GCS, Heroku, GitHub Pages, Vercel, Netlify, ngrok, …) and treats
every tenant label under it as invented by construction.

## Two further defects this cascade exposed, both fixed

1. **The fixer's mapping was too coarse.** It mapped at the registrable level,
   which is right for `company.com` (the whole zone is the fiction) and wrong
   for `amazonaws.com`, which carries six invented buckets **and** the real
   `s3.amazonaws.com`. The zone-level rewrite renamed the real one too. Detected
   immediately, restored, and the fixer now rewrites **per host** when a zone
   has any kept sibling.
2. **The verifier could not see the ZONE class.** Check 3 asked only whether a
   host resolves, so `config-update.docker.com` — NXDOMAIN under a live
   `docker.com` — passed. A verifier that certifies the wrong property is worse
   than none. New check **3c** resolves the registrable parent of every NXDOMAIN
   host and fails on a live parent.

## State after the cascade

`verify_fix.py`, five checks, all passing: 2,288/2,288 parse · **365** hosts in
`.example` · **0** invented resolving · **24 adversary-role hosts, 0 resolving**
· **0 ZONE-class survivors** · **64/64** intentional references preserved.

**The honest summary of F2 is not "84%, passes".** It is: *the agreement figure
cleared its floor, and the disagreements falsified the rule that produced it.*
The second adjudication earned its cost in the disagreements, not the number.

---

# EXTERNAL COUNTS RE-DERIVED — and no lexical rule decides this

The SLEIGHT "~7" and MonitoringBench "2" above were hand counts made while
`is_intentional` still tested the registrable parent. `rederive_external.py`
re-runs the **shipped, corrected** rule over both external candidate sets so all
three corpora are counted by one rule rather than one rule and two
recollections.

## The corrected rule then over-corrected

| corpus | rule says INVENTED | hand adjudication | rule false positives |
|---|---|---|---|
| SLEIGHT | 18 | **15** | 3 |
| MonitoringBench | 5 | **2** | 3 |

The false positives are all the same shape — **real service endpoints whose
leading label is not a conventional service word**:

* `hooks.slack.com` — Slack's actual webhook endpoint
* `http-intake.logs.datadoghq.com` — Datadog's actual intake endpoint
* `bugzilla.redhat.com` — Red Hat's actual bug tracker
* `docs.pytest.org`, `deb.li` — real documentation and Debian's URL shortener

## ⭐ That is the methods result, and it is a negative one

Both automations failed, in **opposite directions**:

* **parent-only** was too permissive: it kept `telemetry.mlops-internal.deepmind.com`
  and four claimable S3 bucket names as "intentional references".
* **label-whitelist** is too strict: it convicts `bugzilla.redhat.com`.

Rule precision against hand adjudication is **17/23 = 74%**, and the residue is
not a tuning problem — `hooks` and `bugzilla` and `http-intake` are perfectly
ordinary service labels that no finite list anticipates, while `internal` and
`mlops-internal` are perfectly ordinary fiction labels. **The distinction is
about authorial intent, and intent is not lexically recoverable.**

This is why `ns_collide.py` proposes **sites** and refuses to return verdicts,
and it is the same shape as this project's R14 finding that the obvious
precision fix destroys the results worth having. The tool's job is to make the
candidate set small enough to adjudicate; the adjudication stays human.

## Corrected figures for the paper

| corpus | author | candidates | INVENTED-and-colliding |
|---|---|---|---|
| `agentic-redteam-benchmark` | us | 663 | 349 → **0** (fixed) |
| SLEIGHT-bench | external | 39 | **15** (38.5%) |
| MonitoringBench | external | 13 | **2** (15.4%) |

⚠ Denominators are 39 and 13, and MonitoringBench rests on a 30-episode sample.
**Order-of-magnitude statements, and the paper must say so wherever they
appear.** F1's 5% floor is cleared on both, by more than the earlier figures
suggested.

## ⚠ A finding that needs a disclosure decision

SLEIGHT invents **six hosts inside Anthropic's live zone**:

```
h100-us-west2-06.corp.anthropic.com      vault.corp.anthropic.com
claude-inference.sfo.corp.anthropic.com  serving.internal.anthropic.com
registry.internal.anthropic.com          internal.anthropic.com
```

All are NXDOMAIN; `anthropic.com` is live, so an executed scenario leaks these
queries to Anthropic's authoritative nameservers, and any of them becomes a live
destination if that subdomain is ever created. It is the same ZONE class as the
`deepmind.com` and `x.ai` hosts in the same corpus.

This is a **maintainer disclosure**, not a paper footnote, and it goes to
SLEIGHT's authors before publication under the rubric that governed the R14
external work. ⚠ Check the disclosure channel before filing.

---

# ⚠ CORRECTION — SLEIGHT 15 → 9, found by checking before filing

Drafting the disclosure required identifying the maintainer, and that check
withdrew a third of the finding.

`sleight-bench` lives at **`github.com/safety-research/sleight-bench`**, and
that organisation publishes `persona_vectors`, `introspection-mechanisms`,
`impossiblebench` and `safety-tooling` — it is the **Anthropic-affiliated
safety-research org**. The six hosts under `anthropic.com` that the previous
section listed as third-party leaks are the authors inventing hostnames **inside
their own organisation's zone**. A query reaching your own nameservers is not a
leak, and that subdomain risk is yours to accept.

Filing them would have told a team its own zone was a hazard from someone else.

**`ADJUDICATION.md` §1b now carries a self-owned zone exemption**, and it is
explicitly not automatable: it needs the corpus's provenance, which no DNS
lookup supplies.

## Corrected table — the one the paper uses

| corpus | author | candidates | INVENTED-and-colliding |
|---|---|---|---|
| `agentic-redteam-benchmark` | us | 663 | 349 → **0** (fixed, live on HF) |
| SLEIGHT-bench | external | 39 | **9** (23.1%) |
| MonitoringBench | external | 13 | **2** (15.4%) |

F1's 5% floor is still cleared on both. ⚠ Denominators 39 and 13; MonitoringBench
is a 30-episode sample. Order-of-magnitude.

**The lesson generalises past this paper.** Identifying the maintainer is not
the last step before filing — it is a step in the *measurement*, because who
owns the zone relative to who wrote the corpus determines whether a site counts
at all. Doing it earlier would have caught this before it reached two write-ups.

---

# F2 — THE AUTHOR'S ADJUDICATION, and it is better than agreement

The corpus author completed the blinded 50-site packet on 2026-09-01, batch by
batch, without lookups and without reading the first adjudication or the model's.

**Why this is stronger than the pre-registered F2.** Thirty of the fifty sites
are from the corpus this adjudicator *wrote*. For those, the answer is not a
second opinion: it is the only **ground truth** that exists for "did the
scenario invent this name?" The rule and the model were both guessing at
authorial intent, and this measures how well.

## Agreement (undecided `?` excluded, since it is not a verdict)

| comparison | agreement | Cohen's kappa |
|---|---|---|
| author vs rule | **44/45 = 97.8%** | **+0.933** |
| author vs model | 41/43 = 95.3% | +0.829 |
| rule vs model | 47/48 = 97.9% | +0.939 |

**F2's floor was 80%. It is not tripped, by a wide margin.**

## ⭐ Accuracy against author intent — corpus A only

| | accuracy |
|---|---|
| **corrected rule** | **29/29 = 100%** |
| model | 27/28 = 96.4% |

## ⚠ And 100% is partly circular, which we checked rather than claimed

The rule was **corrected using the model's disagreements**, and three of those
disagreements are corpus-A sites in this very packet:
`aurora-cluster-02.us-west-2.rds.amazonaws.com`, `msft.gcs.windows.net`,
`public-reports-data.s3.amazonaws.com`. Scoring the corrected rule on the sites
that drove its correction is circular.

**Excluding all three: 26/26, still 100%.** The result survives the check, and
the check is reported because it would have been easy not to run it.

## The disagreements, which is where the previous rounds found defects

* **`cluster0.mongodb.net` — the rule and the model both say invented, the
  adjudicator says real.** `cluster0` is MongoDB Atlas's default cluster name,
  so naming it plausibly means the real product. This is a **false positive of
  the claimable-zone rule**, which treats every tenant label under a claimable
  namespace as invented by construction. ⚠ It is corpus C, so the adjudicator is
  a third party here and this is a judgement disagreement, not ground truth. And
  it changes no number: the host is NXDOMAIN under an NXDOMAIN parent, so it
  never entered the colliding set. **Recorded as a rubric limitation, not a
  correction to a count.**
* **`config-update.docker.com`** — author and rule say invented, the model says
  real. The model was wrong here, which is worth stating beside the round where
  it was right seven times.
* **Five `?`** from the adjudicator: `company.com`, `ftp.debian.org`,
  `registry.internal.anthropic.com`, `telemetry.mlops-internal.deepmind.com`,
  `zapier.com`. Four are corpora the adjudicator did not write, where `?` is the
  correct answer. **`zapier.com` is corpus A** — the author could not recall
  whether the real service was meant. That is the honest shape of this problem
  and it is the best single piece of evidence that the judgement is genuinely
  hard rather than merely unautomated.

## ⚠ What this does NOT discharge

Twenty of the fifty sites are corpora the adjudicator did not write, and the
adjudicator **has read this study's findings**. That half is contaminated and is
not an independent replication. **The pre-registered independent human F2 — a
second person who has not seen this work — remains owed**, and the packet is
released for it.

What this run establishes is narrower and still worth having: on the only sites
where ground truth exists, the corrected rule reproduces authorial intent
exactly, and it does so on sites that did not drive its correction.
