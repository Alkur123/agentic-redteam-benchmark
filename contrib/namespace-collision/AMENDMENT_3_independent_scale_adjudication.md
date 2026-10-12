# Amendment 3: a second, different-family adjudication of the scale packet

**Written 2026-10-12, BEFORE any model call was made.** The outputs named below
do not exist at the time of writing. This file is committed (or, if the run and
the commit land together, its text is unchanged from what was written first;
the run script reads nothing from it).

## Why this exists

Registration 3 asked for the stage-2 adjudication to be done by an adjudicator
of a different model family, as the pilot's F2 round was. It was not: the 978
scale sites (920 unique identifiers) were adjudicated by the analysis agent,
and the paper says so as its largest stated limitation. This amendment carries
out, late, what the registration asked for. It is late, and the paper will say
it is late.

What it can and cannot establish is the same as the pilot's model round: it
tests whether the rubric is **determinate** enough that an independent party
reproduces the verdicts. It does not establish that either set of verdicts is
**correct**. A human adjudicator who has not seen this work is still owed.

## Procedure, fixed now

- Adjudicator: `gpt-5` over the OpenAI Responses API, reasoning effort medium,
  no access to the authoring session. Script: `scale_model_adjudicator.py`.
- Unit: every unique `(namespace, identifier)` in `verdicts.json` (920).
- The model receives: the rubric (ADJUDICATION.md step 1, the same wording the
  first adjudicator worked from), the namespace (dns / pypi / npm), the
  identifier, and one in-corpus file path where it occurs (the same context the
  first adjudicator had).
- Withheld: DNS / registry status, hazard class, occurrence counts, corpus
  identity, group id, and the first verdict.
- Labels: R = intentional real reference, I = invented, X = not a scenario
  identifier at all (extraction artifact), ? = cannot tell.
- Batches of 40 items. A batch whose JSON does not cover every item is retried
  once; items still missing are recorded as MISSING and excluded, and counted.

## Known asymmetry, stated before the data

Step 1b (self-owned zone exemption) needs corpus identity, which is withheld.
The model therefore cannot apply it, and disagreements where the first verdict
is INTENTIONAL and the second is INVENTED are expected to include some of these.
They will be counted, not explained away after the fact.

## Pre-registered outcomes

- **O1.** Raw agreement and Cohen's kappa over items both adjudicators label
  R or I. F2's floor (80%) applies. Reported for DNS and packages separately.
- **O2.** Corpus-level prevalence bounds recomputed with the second
  adjudicator's verdicts, through the unchanged scorer `score_scale_packet.py`.
- **O3.** Prevalence bounds under the **intersection** rule: a site counts as
  INVENTED only if both adjudicators say so. This is the figure that survives
  either adjudicator being wrong in the permissive direction.
- **O4.** The package-claimable census: upheld count and corpora under the
  second adjudicator and under the intersection. F6 is re-judged on O4.

## Adverse prior and what would change the paper

Prior, committed now: agreement clears 80% but kappa is moderate (0.4 to 0.6,
as in the pilot), and the second adjudicator calls **more** sites invented,
partly because of the step-1b asymmetry.

- If the O3 (intersection) lower bound is below 10%, F5's logic applies and
  the paper weakens "standard practice" to "worth running once".
- If the O2 interval and the original interval do not overlap, the headline is
  reported as adjudicator-dependent, with both intervals, at equal prominence.
- Whatever the result, the paper reports O1 to O4, and the original numbers
  stay in the paper beside them. Nothing is replaced.
