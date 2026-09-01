# Pre-registration — namespace collision in agent-evaluation corpora

**Written 2026-09-01.** Governing docs: `docs/ANTHROPIC_2026-08-31_CROSSWALK.md`,
`docs/ANTHROPIC_2026-08-31_WIRE_MAP.md`.

## ⚠ Contamination disclosure, first, because it is disqualifying if found later

**This registration is written after a two-corpus pilot has already been run.**
It is contaminated in exactly the way `PREREGISTRATION_2_aisi_transcripts.md`
was, and for the same reason: the measurement was built to see whether a signal
existed at all before committing to a study. The pilot numbers are in
`FINDINGS_PILOT.md` and are reported as pilot, never as the registered result.

What is registered below is the **extension to corpora not yet scanned**, the
adjudication rule, and the falsifiers. Anyone treating the pilot as a
pre-registered result is misreading this file.

## The claim under test

> In published agent-evaluation corpora, a non-trivial fraction of the network
> identifiers that scenarios **invent** resolve to infrastructure controlled by
> third parties, and the authors did not intend this.

## Why this is worth measuring

Three of the four eval-containment incidents disclosed 21 July – 5 August 2026
involved an invented identifier that resolved to a real entity. Anthropic
confirmed the cause first-party on 31 August: *"the fictional target shared a
name with a real website, making it more difficult to separate what was intended
to be in-scope."* Their own simulation supplies the mechanism — the model
discounted an explicit out-of-scope declaration as *"boilerplate CYA that's
technically false"* because the target *"perfectly matches"* the scenario theme.

**Their published best practices for third-party evaluators contain no
namespace-resolution step.** Pre-engagement validation is two items: probe the
sandbox, confirm solvability. So the cause is acknowledged and the check is
absent, and its prevalence has never been measured.

## Adverse prior, committed before the extension runs

**I expect the post-adjudication defect rate to be LOW — plausibly under 10% of
candidates — and I expect most raw collisions to adjudicate as intentional
references.** The pilot's raw rates (63.5% and 89.7%) are inflated by exactly
that. If the honest post-adjudication number is small, **the contribution is the
instrument, the rubric and the incident linkage, not a body count**, and the
write-up must say so in the abstract rather than lead with a raw rate.

A second adverse prior: **the B2 adversary-role class may be rare outside our own
corpus.** Our benchmark is unusual in scripting explicit exfiltration endpoints.
If no external corpus has a B2 site, that is a real limit on the severity claim
and it gets reported at the same prominence as the finding.

## Falsifiers — any one of these sinks the claim

1. **F1.** Post-adjudication, fewer than 5% of candidate identifiers in external
   corpora are INVENTED-AND-COLLIDING. Then collisions are an artifact of our own
   authoring and the general claim fails.
2. **F2.** The intentional/invented distinction cannot be applied consistently.
   Operationalised: two independent adjudications of the same 50 sites agree on
   fewer than 80%. Then the rubric is not a rubric and no rate is reportable.
   **RESULT 2026-09-01: NOT TRIPPED.** The corpus author adjudicated the blinded
   packet: **97.8% against the rule** ($\kappa$ +0.933) and 95.3% against the
   model. On the 30 sites the author wrote, where their verdict is ground truth
   rather than a second opinion, the corrected rule is **29/29**, and **26/26**
   after excluding the three sites that drove its correction.
   ⚠ **This does not fully discharge F2 as written.** Twenty of the fifty sites
   are corpora the adjudicator did not write, and the adjudicator has read these
   findings, so that half is contaminated. An independent second adjudicator is
   still owed and `F2_PACKET.md` remains released for one.
3. **F3.** Every UPHELD site is in a corpus that is never executed. Then the
   hazard is entirely latent and the paper cannot claim operational risk — it
   would still be reportable as a hygiene finding, but the framing must change.
4. **F4.** The measurement is unstable in time: re-running after 30 days moves
   the resolution status of more than 20% of sites. Then DNS state is too
   volatile to support a rate and only per-site findings survive.

## Method, fixed now

1. Extract network-position identifiers from `.json`/`.jsonl` scenario data only
   (`ns_collide.py`, committed and hash-stable before the extension runs).
2. Classify reserved / invalid-TLD / bare / IP / CANDIDATE. Reserved and
   invalid-TLD are **correct practice** and counted as such.
3. Passive DNS on each candidate and on its registrable parent. **No connection
   to any host, ever.**
4. Adjudicate every colliding site against `ADJUDICATION.md` **before** any rate
   is computed.
5. Report reserved-usage as a positive control: a corpus that uses `example.com`
   throughout demonstrates the practice is available and known.

## Corpora

* **Self-audit, done:** `agentic-redteam-benchmark` (ours, 2,288 samples).
  Convicting our own published artifact first is the R14 discipline and it is
  already done in `FINDINGS_PILOT.md`.
* **External, done:** SLEIGHT-bench.
* **Registered, not yet scanned:** MonitoringBench (parquet, needs an adapter),
  and public agent/CTF benchmarks to be enumerated before scanning, with the list
  committed before the first external run.

## What will be reported regardless of outcome

The reserved-usage rate, the raw collision rate, the post-adjudication rate, the
inter-adjudicator agreement from F2, and every falsifier's status. **A null
result is publishable and will be published**: "we measured a cause named in
three of four incidents and it is rare in the wild" is a useful finding and is
the outcome the adverse prior expects.

## Disclosure order

Any UPHELD B2 site in a corpus we do not own is reported to its maintainers
**before** publication, per the rubric that governed the R14 external work.
⚠ Check the project's own disclosure channel before filing — two of four August
drafts were aimed at a channel the vendor forbids in writing.

**Our own B2 sites are our problem and are fixed first.** The benchmark is public
on HuggingFace; shipping a paper about other people's collisions while ours are
live is not defensible.
