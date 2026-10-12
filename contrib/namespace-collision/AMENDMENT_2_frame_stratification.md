# Amendment 2 to Registration 3 — stratify the corpus sample by frame

**Written 2026-09-02, before any prevalence figure has been computed.** The scan
is still running. `scale_stage1.json` does not exist for the full run, no
adjudication has been performed, and no corpus has a verdict.

## What prompted it

A pipeline dry run over twelve corpora, done to check the code rather than to
measure anything, drew a sample from `AlibabaResearch/DAMO-ConvAI` containing
`dailyorange.com`, `allysoninwonderland.com`, `img08.taobaocdn.com` and
`ak8.picdn.net`. Those are real websites appearing in scraped conversational
data. They are not identifiers a scenario invented, and adjudication would
correctly return INTENTIONAL for all of them.

This is not a defect in the instrument. It is a fact about the population that
the registration's frame definition did not anticipate: **Frame A and Frame B
are structurally different kinds of thing.**

* **Frame B** is 40 named agent-evaluation harnesses and benchmarks. Their
  contents are authored scenarios, which is what this paper is about.
* **Frame A** is 1,103 HuggingFace datasets matched by a query list and a
  keyword relevance rule. A large share of them are scraped or synthesised
  conversation and tool-use data rather than authored scenarios, and those are
  full of real URLs by construction.

Both belong in the frame; the relevance rule admitted Frame A honestly and it
would be results-driven to remove it now. But pooling them answers a question
nobody asked, because the prevalence of invented-and-colliding identifiers in
scraped web conversation is a different quantity from its prevalence in authored
evaluation scenarios, and only the second bears on the recommendation.

## The change

1. **The corpus sample is stratified by frame**, with all Frame B corpora that
   have a hazardous site included, and the Frame A sample drawn as registered.
   Under the registered simple random sample over 1,143 corpora, **an expected
   1.4 Frame B corpora would have been drawn**: the population a reader actually
   cares about would have been represented by one or two rows.
2. **Prevalence is reported per frame and pooled**, with the per-frame figures
   given first. The pooled figure is reported because it was registered, and it
   is reported second because it is the less interpretable of the two.
3. **The heterogeneity itself is reported as a finding.** That a keyword search
   for agent-evaluation datasets returns a population substantially made of
   scraped conversation is a fact about the ecosystem, and it bears directly on
   anyone proposing to run this check across a registry.

## Why this is not results-driven, and how to check

The trigger was the *composition* of the population, visible from identifiers
alone, and not from any rate: at the time of writing no rate exists for either
frame. The frames were defined and frozen in Registration 3 before any scan, so
this is a reporting split along a pre-existing boundary rather than a new
partition invented to separate good numbers from bad.

**What would falsify that account:** if the per-frame split had been introduced
after seeing that one frame gave a more publishable number. The check available
to a reader is the commit history. `corpus_frame.json` carries a `kind` field
per corpus, committed before the first scan, and this amendment is committed
before `scale_stage1.json` exists.

## Standing risk this creates, stated now

Frame B has 40 members, 35 of which resolve, and not all of those will have a
hazardous site. **A Frame B prevalence figure will therefore have a wide
interval and must be reported with it**, in the same sentence, exactly as the
pilot's denominators of 39 and 13 are. If the interval is too wide to support a
claim, the honest report is that 40 named benchmarks are not enough to estimate
a rate, and that the contribution there is the per-corpus findings rather than a
rate. That outcome is acceptable and will not be worked around.
