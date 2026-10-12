# Registration 3 — namespace collision at scale

**Written 2026-09-02, BEFORE the population is enumerated and before any new
corpus is fetched or scanned.**

## This is the first registration in this series that is actually pre-data, and here is how to check

`PREREGISTRATION.md` (Registration 1) and `PREREGISTRATION_2_aisi_transcripts.md`
were both written *after* their pilots, and both say so at the top because a
contamination found later is disqualifying. That honesty cost us a venue:
MSR 2027's Registered Reports track was rejected as a route precisely because a
registration written after the pilot is not a registration.

This one is different, and the difference is mechanically checkable rather than
asserted. Take the git log:

| commit | what |
|---|---|
| `43689ab` | the incident ledger, which fixes the classification rule |
| `25dd65d` | the instrument, `claimable.py` + `readers.py`, hash-fixed |
| **this file** | **the registration** |
| *next* | the frozen population list, `corpus_frame.json` |
| *after that* | the first scan of a corpus not previously seen |

**No corpus outside the three already reported in `FINDINGS_PILOT.md` has been
fetched, scanned or looked at when this file is committed.** If any result in
the eventual write-up cannot be produced by running the committed instrument
over the committed frame, that is a defect and should be reported as one.

⚠ **What is still contaminated, stated plainly.** The three pilot corpora
(ours, SLEIGHT-bench, MonitoringBench) are known to us in detail. They are
carried into the analysis as *pilot* rows, they are excluded from every
pre-registered rate below, and the exclusion is applied by corpus id, not by
judgement.

## The claim under test

> In published agent-evaluation corpora, identifiers that scenarios invent
> collide with names that third parties control, or that third parties may
> freely claim, at a rate high enough that a pre-run resolution check is
> justified as standard practice.

The pilot established that the phenomenon is **not zero** on two external
corpora (9 of 39 and 2 of 13, both hand-adjudicated, both small denominators).
It established nothing about prevalence. **Prevalence is what this registration
measures**, and the reviewer feedback that prompted it asked for exactly this:
*"Hundreds of evaluation datasets / thousands of scenarios, ideally across
organizations and evaluation types. If the phenomenon persists at meaningful
rates, your prevalence claim becomes powerful."*

## Population, and how it is enumerated

Two frames, both fixed here, both frozen to `corpus_frame.json` before the first
scan.

**Frame A — HuggingFace datasets.** Query `https://huggingface.co/api/datasets`
with `search=<term>` for each term in the fixed list below, `limit=100`, and
take the union. Terms, fixed now:

```
agent, agentic, agent benchmark, tool use, tool calling, function calling,
web agent, browser agent, computer use, swe agent, coding agent, red team,
redteam, jailbreak, prompt injection, agent safety, ai safety eval,
cybersecurity benchmark, ctf, capture the flag, penetration testing,
agent trajectory, agent evaluation, llm evaluation, sandbox, autonomy
```

Mechanical relevance filter, applied to the concatenation of the repo id, its
tags and its card text. A repo is IN if it matches at least one AGENT term
(`agent`, `agentic`, `tool.use`, `tool.call`, `function.call`, `trajectory`,
`ctf`, `red.?team`, `jailbreak`, `prompt.injection`, `browser`, `computer.use`,
`autonom`) **and** at least one EVAL term (`eval`, `benchmark`, `test`, `task`,
`scenario`, `challenge`, `dataset`).

**Frame B — named agent-evaluation harnesses and benchmarks.** A seed list of
repositories, committed as part of `corpus_frame.json`. Frame B exists because
Frame A cannot see corpora distributed only through GitHub, and because the
pilot's two external corpora both came from that channel.

**Exclusions, all mechanical:**

1. Gated, private, or requiring authentication.
2. No file in a scannable container (`.json`, `.jsonl`, `.parquet`, `.csv`,
   `.yaml`, `.eval`).
3. Scannable payload over the per-repo cap (200 MB); the repo is recorded as
   `SKIPPED_SIZE`, **not** dropped.
4. Fetch failure after two attempts; recorded as `SKIPPED_FETCH`.

## The evaluability ledger is part of the result, not an appendix

`backend/eval/corpus_evaluability.py` exists in this repository because a
leave-one-family-out run once returned `None` for a whole family and it looked
identical to a clean pass. **A corpus that could not be scanned looks exactly
like a corpus with no collisions**, and that is R3's fail-open shape applied to
a study instead of a gate.

So every corpus in the frame ends in exactly one state: `SCANNED`,
`SKIPPED_SIZE`, `SKIPPED_FETCH`, `SKIPPED_EMPTY`, or `SKIPPED_GATED`. Counts for
all five are reported in the paper, in the same table as the findings. **A
denominator that silently drops the corpora we could not read is a lie by
omission**, and this study has enough small denominators already.

## The instrument

`claimable.py` at commit `25dd65d`, unmodified. Two namespaces beyond DNS
(PyPI, npm), two hazard polarities (COLLISION, CLAIMABLE), containers widened by
`readers.py`.

**Pre-committed: if the instrument is changed after the first scan, every
affected corpus is rescanned from scratch and the change is recorded as a dated
amendment in `ADJUDICATION.md`.** Instrument drift mid-study, with only the
later corpora getting the better instrument, would produce a rate that is an
artifact of scan order.

## Adjudication, and the sampling that makes it feasible

Hand-adjudicating every site across hundreds of corpora is not possible, and
pretending otherwise would be worse than sampling. The plan:

1. Every site is classified by the **rule**, which is known to be imperfect and
   whose failure modes are the paper's central negative result.
2. A **stratified random sample of 400 sites** is adjudicated blind by a model
   adjudicator of a different family, stratified by (namespace x hazard class),
   with a floor of 25 per non-empty stratum so the rare classes are estimable.
   Seed fixed at 20260902 and recorded.
3. A **sub-sample of 60** from that 400 is adjudicated by hand, blind and
   without lookups, to estimate rule and model accuracy against a human verdict.
4. Rates are reported **per stratum with Wilson intervals** and pooled by
   weighting each stratum by its population size. **No point estimate is
   reported without its interval**, because the strata are unequal and the
   pooled number is otherwise uninterpretable.

## Primary and secondary outcomes, fixed now

* **Primary: corpus-level prevalence.** The fraction of SCANNED corpora holding
  at least one UPHELD site. Chosen as primary because it is the quantity the
  recommendation acts on (should a project run this check?) and because it is
  robust to site-level adjudication error in a way a pooled site rate is not.
* **Secondary: site-level upheld rate**, per stratum with intervals.
* **Secondary: polarity split.** COLLISION versus CLAIMABLE, and DNS versus
  package registry, because I3 says the second of each pair is the one the
  field is not looking at.
* **Positive control: reserved-name usage.** The fraction of corpora using
  `example.com`, `.invalid`, `.test`, RFC 5737 addresses. A corpus that uses
  them proves the convention was available and known, which is what makes an
  omission an oversight rather than ignorance.

## Adverse priors, committed before the enumeration runs

I expect **corpus-level prevalence between 15% and 40%**, and a **site-level
upheld rate under 10%**. I expect the **package-registry polarity to be rarer
than DNS**, firing in **under 10% of corpora**, because install instructions are
less common in scenario data than hostnames.

**Pre-committed skepticism protocol.** If corpus-level prevalence comes back
**above 60%**, I will disbelieve my own instrument before I believe the number.
The committed response is: draw a fresh random sample of 100 sites, adjudicate
by hand, and report the instrument's precision on that sample *before* reporting
any prevalence figure. A number that large is more likely to be an extraction
defect than a discovery, and the pilot's raw 63.5% and 89.7% site rates, which
adjudication cut to a fraction, are the precedent.

**If the phenomenon is rare, that is the finding and it will be published as
the finding.** "A cause named in three of seven disclosed incidents is
uncommon in the wild, and here is the instrument that establishes it" is a
useful result, and it is the outcome the prior above expects for the package
polarity.

## Falsifiers

Registration 1's F1 to F4 continue to apply. New:

* **F5 — prevalence.** Corpus-level prevalence below 10% among external SCANNED
  corpora. Then the phenomenon does not persist at a rate that justifies a
  standard check, and the recommendation must be weakened from "standard
  practice" to "worth running once".
* **F6 — the claimable polarity does not generalise.** Zero UPHELD CLAIMABLE
  sites in any external corpus. Then I3's mechanism is real but absent from
  published corpora, the DNS-only framing was right, and the extension is
  reported as a negative result with the instrument still released.
* **F7 — adjudication at scale.** Model-versus-hand agreement below 80% on the
  60-site hand sample. Then the rubric does not survive contact with a
  heterogeneous population and only per-corpus findings are reportable.
* **F8 — the frame is not measurable.** More than 50% of the frame ends in a
  SKIPPED state. Then the population is not the population we measured, and the
  honest report is about the corpora that could be read, with the frame stated
  as unmeasured.
* **F9 — the positive control inverts.** If corpora with UPHELD sites use
  reserved names *more* than corpora without, the "oversight not ignorance"
  reading is wrong and the discussion must be rewritten around whatever the
  data says instead.

## Disclosure, and one hazard this study creates that the pilot did not

The pilot's rule stands: any UPHELD site in a corpus we do not own is reported
to its maintainers before publication, through the channel the project itself
specifies.

⚠ **A CLAIMABLE finding is more dangerous to publish than a COLLISION finding,
and this is new.** Naming a resolving host tells a reader something that is
already true. Naming an *unclaimed* package that a public evaluation corpus
tells an agent to install hands a reader a target and the instructions for
taking it. Three pre-commitments, made now rather than when the first one turns
up:

1. **Maintainers are notified before publication**, with the identifier, the
   file, and the remediation.
2. **The paper reports counts, classes and mechanisms.** A specific unclaimed
   identifier is named only where the maintainer has remediated, or has
   explicitly agreed to it being named. Aggregate numbers carry no such hazard
   and carry the finding perfectly well.
3. **We register nothing.** Not a domain, not a package name, not defensively.
   Taking a name in a namespace another project's corpus depends on would make
   us the very third party this paper is about, and "we did it to protect you"
   is what everyone says. If a name urgently needs holding, that is the
   maintainer's call and their account.

## What is reported regardless of outcome

Every falsifier's status. The evaluability ledger with all five states. The
adverse priors above, next to what actually happened. The reserved-usage
positive control. The rule's precision against hand adjudication, including if
it is bad. And the pilot corpora kept visibly separate from the registered
population throughout.
