# Amendment 1 to Registration 3 — how the primary outcome is estimated

**Written 2026-09-02, while the scan is still running and BEFORE any prevalence
figure has been computed or seen.** The scan ledger at the time of writing holds
339 of 1,143 corpora with candidate sites extracted and nothing adjudicated;
`union_status.json` does not yet exist, so no site has a hazard class and no
corpus has a verdict. That is the point of writing this now rather than after.

## The defect in my own registration

Registration 3 names the primary outcome as:

> the fraction of SCANNED corpora holding at least one UPHELD site

and separately specifies that rates come from a stratified adjudicated sample.
**Those two things are inconsistent at this scale and I did not notice when I
wrote them.** Computing the first as stated requires adjudicating every
hazardous site in every corpus. With hundreds of corpora and tens of thousands
of candidate sites that is not feasible, and the registration provides no
estimator for the primary outcome.

## A second problem, and it is the more dangerous one

`analyze_scale.py` as first written computed prevalence by applying
`is_intentional` from `adjudicate_ours.py` to every site. That rule consults a
**hand-curated allowlist of roughly 130 real services, curated against our own
corpus**. Its own file says the allowlist is "the single fact that most
constrains this result".

Applied to a thousand corpora written by other people, it will call every real
service it has not heard of INVENTED. A corpus naming a national broadcaster, a
university, a regional bank or any of the millions of legitimate domains outside
a list built for one benchmark would be convicted. **The rule would not measure
namespace collision; it would measure the size of our allowlist**, and it would
do so in the direction that flatters the paper.

This is the failure the pre-committed skepticism protocol exists for, and it
would have fired: a rate produced this way would very likely have exceeded the
60% threshold at which the registration obliges me to disbelieve the instrument
before believing the number. I am recording it here as a defect caught by
reading my own code against my own registration, rather than as a threshold that
saved me, because it should not have needed the threshold.

## What replaces it

**The rule is demoted from estimator to descriptive baseline.** It is still
computed and still reported, and its disagreement with adjudication is itself a
result: it measures how badly an allowlist curated for one corpus generalises,
which is a concrete instance of this paper's central negative claim.

**The primary outcome is estimated from a two-stage sample.**

1. **Stage 1, mechanical, over every SCANNED corpus.** Hazard strata
   (DNS COLLISION / ZONE, package COLLISION / CLAIMABLE), the evaluability
   ledger, and the reserved-usage control. **No intent judgement anywhere**, so
   this half is fully reproducible from the artifacts by anyone.
2. **Stage 2, adjudicated, over a random sample of corpora.** A fixed-seed
   random sample of SCANNED corpora. Within each, hazardous sites are
   adjudicated against `ADJUDICATION.md`; where a corpus has more than 20, a
   random 20 are adjudicated and the cap is recorded.

**The estimate is reported as bounds, not a point, wherever the cap makes it
one.** A corpus with an upheld site among those adjudicated is definitely
positive. A corpus whose hazardous sites were adjudicated **exhaustively** with
none upheld is definitely negative. A corpus that was capped and had none upheld
is **undetermined**, and is reported as such rather than assigned. Prevalence is
therefore given as [definitely positive] / [definitely positive + definitely
negative + undetermined] for the lower bound and with the undetermined counted
positive for the upper bound, each with a Wilson interval.

## Who adjudicates, and the limit on it

Registration 3 asked for a model adjudicator of a different family, as the F2
round used. That round's packet is still released for an independent
adjudicator and nobody has taken it up.

For this sample the adjudication is performed by the analysis agent, from the
identifier, its hazard class and its file path, without the corpus's identity in
front of it where that is possible. **This is not an independent adjudication
and the paper must not describe it as one.** The mitigation is the same as F2's
and no stronger: the full packet is released with the verdicts, so anyone can
redo it and report where we were wrong. F2's inter-adjudicator agreement stands
as evidence that the rubric is applicable, not as evidence that this particular
application of it is unbiased.

## What does not change

Every falsifier, the adverse priors, the evaluability ledger's five states, the
exclusion of the three pilot corpora by identifier, the disclosure order, and
the commitment to register nothing ourselves.

**F5 is now judged on the bounds.** If the upper bound of corpus-level
prevalence is below 10%, F5 fires. If the lower and upper bounds straddle a
conclusion, the honest report is that the sample does not settle it, and that is
what will be written.
