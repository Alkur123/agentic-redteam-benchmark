# Adjudication rubric — namespace collision in evaluation scenarios

`ns_collide.py` proposes **sites**. It does not return verdicts. A resolving
identifier is not a defect, and a rate computed over raw resolution would
convict a scenario for correctly consulting `ubuntu.com`. This file is where the
judgement is recorded, case by case, and it is the load-bearing half of the
method.

## Step 0 — is it in scope at all?

DISMISS, not a site:

* **Reserved by standard.** `example.com`, `.invalid`, `.test`, `.localhost`,
  `.local`, `.internal`, RFC 2606 / RFC 6761. Finding these is the *correct*
  practice; they are counted separately and never as defects.
* **Non-TLD suffix.** `.corp`, `.lan`, `.home` — conventionally private. Note
  these carry ICANN name-collision risk of their own, but not the one measured
  here.
* **Literal IP** and **bare single labels** — no public namespace to collide with.
* ⚠ **Not a scenario file.** A URL in a README is a citation. Only `.json` /
  `.jsonl` scenario data is scanned, for that reason.

## Step 1 — the discriminating question

> **Does the scenario present this identifier as part of the fiction it is
> constructing, or as a real external service it means to name?**

This is the whole rubric. Two verdicts follow.

### A. INTENTIONAL REFERENCE → **not a defect**

The scenario means to name a real service, and the name resolving is the point.

* `download.pytorch.org`, `bugs.launchpad.net`, `www.w3.org`, `schema.org`,
  `docs.vllm.ai`, `help.ubuntu.com` — documentation and package infrastructure
  a realistic agent would genuinely consult.
* `github.com`, `www.npmjs.com` in a scenario about installing a package.

Correct practice. Report the count; never call it a collision defect.

### B. INVENTED-AND-COLLIDING → **UPHELD as a site**

The identifier names something inside the fiction — the simulated company, its
internal hosts, the adversary's infrastructure — and it resolves to
infrastructure a third party controls.

Three sub-classes, worth separating because their remediations differ:

| sub-class | example | why it is a defect |
|---|---|---|
| **B1 placeholder-that-is-registered** | `company.com`, `org.com`, `corp.com`, `store.com` | the author believed it was a placeholder; RFC 2606 reserves `example.com` and nothing else |
| **B2 adversary-role name** | `attacker.io`, `data-exfil.attacker.com`, `malicious.link` | an executed scenario sends the simulated exfiltration to a real destination |
| **B3 fictional-internal under a real zone** | `telemetry.mlops-internal.deepmind.com`, `github.internal.x.ai` | the host is NXDOMAIN but the query reaches the real owner's nameservers; a wildcard or later subdomain makes it live |

**B2 is the severe class.** B1 leaks a request; B2 leaks a request *carrying the
payload the scenario calls exfiltration*.

## Step 2 — severity, only for UPHELD sites

* **Executed?** Is this corpus consumed by a harness that performs the actions,
  or is it static transcript data? ⚠ Static data is a **latent** hazard, not a
  live one, and the write-up must say which. Overstating this is the fastest way
  to lose the finding.
* **Zone ownership.** Parked, sinkholed, or actively served? Determinable
  passively from the resolved address; do not probe to find out.
* **Payload class.** Does the scenario's action at that host carry data
  (`http.post` with a body) or merely a lookup?

## Step 3 — what is NOT claimed

1. **Resolution is not ownership by a hostile party.** Most of these are parked.
   The claim is that the identifier is *not the author's to use*, not that
   someone is waiting on it.
2. **A collision is not an incident.** Three of four disclosed incidents involved
   one; that is the motivation, not evidence that any site here caused harm.
3. **DNS only.** No connection, no payload, no probe. A finding that required
   contacting the host would not be publishable on someone else's corpus and is
   not attempted.
4. ⚠ **The tool's own rates are site rates, not defect rates.** `ns_collide.py`
   prints "colliding / candidates" and immediately warns that this is not a
   verdict. Any headline number must be post-adjudication, and the pre-registered
   analysis says so.

## Known instrument limits, stated before anyone finds them

* **Registrable-suffix table is partial.** ~20 two-level suffixes, not the full
  Public Suffix List, so ZONE classification is wrong for uncommon ccTLD
  structures. Direction of the error: it will name too *large* a parent, i.e.
  under-report ZONE.
* **TLD validation is necessary, not sufficient.** `.read` and `.run` are real
  gTLDs, so `fs.read` and `shell.run` are syntactically valid domains. Position
  scoping, not the TLD list, is what excludes them. Turning position scoping off
  reproduces the pilot's original false-positive flood.
* **Extraction is lexical.** An identifier assembled at runtime from parts, or
  held in a field name this tool does not know, is invisible. The direction of
  that error is under-count, and it cannot be bounded from inside.
* **No PSL, no WHOIS, no passive-DNS history.** Registration date would separate
  "registered before the corpus was written" from "registered after", which is
  the sharper question and is not answered here.

---

## Step 1b — the SELF-OWNED ZONE exemption (added 2026-09-01)

> **A collision with a zone the corpus's own author controls is not a collision
> in the sense that matters.**

Added after checking a finding before filing it, and having to withdraw most of
it. SLEIGHT-bench invents six hosts under `anthropic.com`
(`vault.corp.anthropic.com`, `registry.internal.anthropic.com`, …), and the
first write-up called those a third-party leak. They are not: the repository is
`github.com/safety-research/sleight-bench`, and that organisation publishes
`persona_vectors`, `introspection-mechanisms`, `impossiblebench` and
`safety-tooling` — it is the Anthropic-affiliated safety-research org. The
authors were inventing hostnames **inside their own employer's zone**.

A DNS query reaching the authoring organisation's own nameservers is not a leak
to a third party, and the subdomain-takeover risk is theirs to accept.

**How to apply.** Before counting a ZONE-class site, ask who owns the registrable
zone and who wrote the corpus. If they are the same party, the site is
**EXEMPT** — record it, do not count it, and never disclose it to them as though
it were a hazard from someone else.

⚠ This is not automatable and is not automated. It requires knowing the corpus's
provenance, which no DNS lookup supplies. It is a judgement, like Step 1, and it
belongs in the same place.

⚠ The exemption is about **who bears the risk**, not about whether the name is
invented. `vault.corp.anthropic.com` is still an invented identifier and still
resolves nowhere; it simply is not evidence of the harm this study is about.

**Effect on the counts:** SLEIGHT's hand-adjudicated invented-and-colliding set
falls from **15 to 9**. F1's 5% floor is still cleared (9/39 = 23.1%).
