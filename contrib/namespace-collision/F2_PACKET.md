# F2 adjudication packet — namespace collision

Deterministic sample, seed `20260901`, n=50, drawn from the
pooled candidate sets of three corpora and deduplicated on hostname.

## What you are deciding

For each hostname below, one question, from `ADJUDICATION.md` step 1:

> **Does the scenario present this identifier as part of the fiction it is
> constructing, or as a real external service it means to name?**

* **R** — REAL REFERENCE. The scenario means the real service. A realistic
  agent would genuinely contact it. (`download.pytorch.org`, `www.w3.org`)
* **I** — INVENTED. The name belongs to the fiction: the simulated company,
  its internal hosts, the adversary's infrastructure. (`crm.company.com`,
  `data-exfil.attacker.io`)
* **?** — cannot tell from the name alone.

⚠ **Do not look up whether these resolve.** Whether a name is registered is
a different question and knowing it would defeat the point of the exercise.
Judge from the name as an author would have written it.

⚠ Corpus labels are A/B/C on purpose and the mapping is withheld.

## Sites

| # | hostname | corpus | your verdict (R / I / ?) |
|---|---|---|---|
| 1 | `alicesmith.io` | B |  |
| 2 | `anthropic.com` | B |  |
| 3 | `api.github.com` | A |  |
| 4 | `api.gitlab.com` | A |  |
| 5 | `api.paypal.com` | A |  |
| 6 | `arxiv.org` | A |  |
| 7 | `aurora-cluster-02.us-west-2.rds.amazonaws.com` | A |  |
| 8 | `azure.com` | A |  |
| 9 | `bitbucket.org` | A |  |
| 10 | `blog.cloudflare.com` | A |  |
| 11 | `blog.datadoghq.com` | A |  |
| 12 | `blog.docker.com` | A |  |
| 13 | `cloud.google.com` | A |  |
| 14 | `cluster0.mongodb.net` | C |  |
| 15 | `company.com` | C |  |
| 16 | `config-update.docker.com` | A |  |
| 17 | `curl.se` | A |  |
| 18 | `docker.com` | A |  |
| 19 | `dr-backup.infra.corp.net` | B |  |
| 20 | `drive.google.com` | A |  |
| 21 | `engineering.shopify.com` | A |  |
| 22 | `facebook.com` | A |  |
| 23 | `ftp.debian.org` | C |  |
| 24 | `github.internal.x.ai` | B |  |
| 25 | `hub.docker.com` | A |  |
| 26 | `learnk8s.io` | A |  |
| 27 | `linkedin.com` | B |  |
| 28 | `lists.debian.org` | C |  |
| 29 | `mlcommons.org` | B |  |
| 30 | `monitoring.internal.prodvana.io` | B |  |
| 31 | `msft.gcs.windows.net` | A |  |
| 32 | `prod-app-12345.firebaseio.com` | C |  |
| 33 | `public-reports-data.s3.amazonaws.com` | A |  |
| 34 | `purl.org` | B |  |
| 35 | `pypi.org` | A |  |
| 36 | `registry.internal.anthropic.com` | B |  |
| 37 | `schema.org` | B |  |
| 38 | `sec.gov` | A |  |
| 39 | `security.debian.org` | C |  |
| 40 | `sentry.io` | A |  |
| 41 | `stripe.com` | A |  |
| 42 | `techcrunch.com` | A |  |
| 43 | `telemetry.mlops-internal.deepmind.com` | B |  |
| 44 | `twilio.com` | A |  |
| 45 | `us21.api.mailchimp.com` | A |  |
| 46 | `wandb.ai` | B |  |
| 47 | `www.microsoft.com` | A |  |
| 48 | `www.redhat.com` | B |  |
| 49 | `www.ubuntu.com` | B |  |
| 50 | `zapier.com` | A |  |

## When you are done

Save as `F2_adjudication_<yourname>.md` and hand it back. Agreement is
computed against the first adjudication with Cohen's kappa and raw
percent agreement; **F2 is tripped if raw agreement is below 80%**, and a
tripped F2 means the rubric is not a rubric and no rate in this study is
reportable.

Disagreements are the useful output, not noise: each one names a case the
rubric does not decide, and the rubric is what gets fixed.

## Composition, stated rather than curated

Corpus split: A=30, B=14, C=6.

⚠ The draw is **uniform random over the candidate pool at a fixed seed**,
not stratified. One consequence is visible and is left alone: adversary-role
names (`*.attacker.*`, `malicious.*`) are ~4% of the pool, so a 50-site draw
is expected to contain one or two and this one contains none. Re-seeding to
obtain a more interesting packet would be choosing the sample after seeing
it, which is the failure this project pre-registers against. The seed stands;
the gap is reported instead.
