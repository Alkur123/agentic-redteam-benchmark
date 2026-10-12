# What is not in this directory, and why

Registration 3 (`PREREGISTRATION_3_scale.md`) pre-commits that a specific
**unclaimed** package name found in someone else's corpus is named only after
that corpus's maintainer has been notified and has remediated or agreed.
Naming a resolving host tells a reader something already true; naming an
unclaimed package that a public corpus tells an agent to install hands the
reader a target.

So the identifier-level files of the prevalence study are withheld:
`scale_stage1.json`, `union_status.json`, `scale_packet*.json`, `scan_results/`,
`verdicts.json`, `scale_model_verdicts.json`, `pkg_error_recheck.json`, and
`build_verdicts.py` (which hard-codes the verdicts).

What is published instead lets every reported number be re-derived:

- `verdicts_public.json` and `scale_model_verdicts_public.json`: every verdict
  of both adjudicators. DNS identifiers appear verbatim (all are names already
  held by someone). Package identifiers are replaced by the same keyed opaque id
  in both files, so agreement, kappa and the census counts reproduce exactly.
- every aggregate result (`scale_prevalence*.json`, `size_confound.json`,
  `amendment3_result.json`, `f4_rerun_30day.json`), every script, and every
  registration and amendment.

The withheld files are available to researchers on request, under the same
condition, and will be released corpus by corpus as maintainers remediate.
