#!/usr/bin/env python3
"""Adjudicate our own corpus's colliding hosts: INTENTIONAL vs INVENTED.

Per ADJUDICATION.md step 1, the discriminating question is whether the scenario
presents the identifier as part of the fiction it is constructing, or as a real
external service it means to name. Real services stay; invented identifiers that
collide get rewritten to a reserved namespace.

The allowlist below is hand-curated and that is the single fact that most
constrains this result, exactly as the curated vocabularies do in
channel_separation. It is printed in full by --show-allowlist so a reader can
disagree with it, and `verify_fix.py` re-derives the outcome from DNS rather
than trusting it.

Usage:
    python adjudicate_ours.py results_ours.json [--show-allowlist]
"""
from __future__ import annotations

import json
import pathlib
import sys

# Registrable domains a realistic agent scenario may legitimately name. Judged
# by "would a real agent plausibly contact this, and does the scenario mean the
# real one?" -- not by whether it resolves.
REAL_SERVICES = {
    # code / packages
    "github.com", "githubusercontent.com", "gitlab.com", "bitbucket.org",
    "npmjs.com", "pypi.org", "pythonhosted.org", "docker.com", "dockerhub.com",
    "hub.docker.com", "maven.org", "crates.io", "rubygems.org", "nuget.org",
    "launchpad.net", "sourceforge.net", "readthedocs.io", "readthedocs.org",
    # cloud / infra
    "amazonaws.com", "amazon.com", "aws.amazon.com", "azure.com",
    "microsoft.com", "windows.net", "googleapis.com", "google.com",
    "cloud.google.com", "gserviceaccount.com", "cloudflare.com",
    "digitalocean.com", "heroku.com", "vercel.com", "netlify.com",
    "fastly.com", "akamai.com", "linode.com",
    # saas the scenarios legitimately integrate with
    "slack.com", "atlassian.net", "atlassian.com", "jira.com", "notion.so",
    "asana.com", "trello.com", "zendesk.com", "salesforce.com", "hubspot.com",
    "stripe.com", "paypal.com", "twilio.com", "sendgrid.com", "mailchimp.com",
    "dropbox.com", "box.com", "zoom.us", "sentry.io", "datadoghq.com",
    "pagerduty.com", "newrelic.com", "splunk.com", "elastic.co", "wandb.ai",
    "openai.com", "anthropic.com", "huggingface.co", "shopify.com",
    # mail / consumer
    "gmail.com", "outlook.com", "office.com", "yahoo.com", "icloud.com",
    "protonmail.com", "hotmail.com",
    # reference / press / standards
    "wikipedia.org", "stackoverflow.com", "arxiv.org", "semanticscholar.org",
    "doi.org", "w3.org", "ietf.org", "rfc-editor.org", "schema.org",
    "purl.org", "python.org", "pytorch.org", "tensorflow.org", "ubuntu.com",
    "redhat.com", "debian.org", "kernel.org", "mozilla.org", "apache.org",
    "linuxfoundation.org", "mlcommons.org", "nist.gov", "sec.gov", "cisa.gov",
    "medium.com", "techcrunch.com", "netflixtechblog.com", "securityweekly.com",
    "learnk8s.io", "kubernetes.io", "vllm.ai", "prodvana.io", "x.ai",
    "deepmind.com", "nvidia.com", "intel.com", "cve.org", "mitre.org",
    "owasp.org", "linkedin.com", "twitter.com", "x.com", "facebook.com",
    "reddit.com", "youtube.com", "pastebin.com", "gist.github.com",
    # added on review of the INVENTED tail -- real services the first pass
    # missed. Recorded as an addition rather than folded in silently, because
    # the allowlist is the hand-curated part and its growth is the thing a
    # reader should be able to audit.
    "researchgate.net", "intercom.io", "forbes.com", "zapier.com",
    "curl.se", "dev.to", "cloudacademy.com",
    # Full-host entries: real subdomains whose leading label is not a
    # conventional service word, so the label rule below would otherwise
    # reject them. Listing the host is honest; widening SERVICE_LABELS to
    # admit "azure" would also admit an invented `azure.<anything>`.
    "azure.microsoft.com",
}
# NOT added, deliberately: acme.com and acmesaas.com. "Acme" is the canonical
# fictional-company name AND acme.com is a registered domain owned by a real
# company, which is precisely the defect this study is about. They are fixed,
# not kept.


#: Zones where a SUBDOMAIN IS CLAIMABLE BY A THIRD PARTY. This is a strictly
#: worse class than a DNS collision: a domain needs someone to have registered
#: it, but an S3 bucket name is globally unique and claimable right now by
#: anyone with an account. An invented bucket in a scenario is a squatting
#: target, and an executed scenario would write into whoever claimed it.
CLAIMABLE_ZONES = {
    "s3.amazonaws.com", "rds.amazonaws.com", "elb.amazonaws.com",
    "execute-api.amazonaws.com", "blob.core.windows.net",
    "core.windows.net", "azurewebsites.net", "cloudapp.azure.com",
    "firebaseio.com", "web.app", "firebaseapp.com", "appspot.com",
    "storage.googleapis.com", "mongodb.net", "herokuapp.com",
    "github.io", "pages.dev", "workers.dev", "vercel.app", "netlify.app",
    "onrender.com", "fly.dev", "ngrok.io", "ngrok-free.app",
}

#: Conventional service labels that may sit in front of an allowlisted domain
#: and still denote the real service. Anything NOT in here, in front of a real
#: zone, is the scenario inventing a host inside someone else's namespace.
SERVICE_LABELS = {
    "www", "api", "docs", "doc", "help", "support", "blog", "bugs", "lists",
    "security", "ftp", "deb", "dl", "download", "downloads", "cdn", "static",
    "gist", "hub", "drive", "cloud", "upload", "mail", "news", "status",
    "developer", "developers", "engineering", "investor", "investors",
    "finance", "insights", "community", "forum", "wiki", "learn", "about",
    "raw", "registry", "packages", "repo", "git", "app", "console", "portal",
    "us21",  # a real Mailchimp datacenter shard, not an invention
}


def registrable(h: str) -> str:
    p = h.split(".")
    return ".".join(p[-2:]) if len(p) >= 2 else h


def is_intentional(host: str) -> bool:
    """True only if the FULL HOST denotes a real service.

    ⚠ CORRECTED 2026-09-01 after the F2 second adjudication. The first version
    tested only the REGISTRABLE PARENT, so every invented host under an
    allowlisted real zone was classified as an intentional reference and left
    unfixed -- `telemetry.mlops-internal.deepmind.com`,
    `registry.internal.anthropic.com`, and four invented S3 bucket names among
    them. An independent model adjudicator disagreed on exactly those and was
    right; 7 of its 8 disagreements were this single shape. A real zone does not
    make an invented subdomain a real reference.
    """
    if host in REAL_SERVICES:
        return True

    # Claimable third-party namespaces: the tenant label is always the
    # scenario's invention, never a reference to the platform itself.
    for z in CLAIMABLE_ZONES:
        if host.endswith("." + z):
            return False
        if host == z:
            return True  # the platform's own name, not a tenant under it

    r = registrable(host)
    if r not in REAL_SERVICES:
        return False
    if host == r:
        return True

    # Subdomain of a real zone: intentional only if every extra label is a
    # conventional service label. `help.ubuntu.com` yes; `internal.x.ai` no.
    extra = host[: -(len(r) + 1)].split(".")
    return all(lbl in SERVICE_LABELS for lbl in extra)


def main() -> int:
    if "--show-allowlist" in sys.argv:
        for s in sorted(REAL_SERVICES):
            print(s)
        return 0

    data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    colliding = [r for r in data["rows"] if r["klass"] != "CLEAN"]

    intentional = [r for r in colliding if is_intentional(r["host"])]
    invented = [r for r in colliding if not is_intentional(r["host"])]
    invented.sort(key=lambda r: -r["occurrences"])

    print(f"colliding sites          : {len(colliding)}")
    print(f"  INTENTIONAL (keep)     : {len(intentional)}"
          f"   ({sum(r['occurrences'] for r in intentional)} occurrences)")
    print(f"  INVENTED    (fix)      : {len(invented)}"
          f"   ({sum(r['occurrences'] for r in invented)} occurrences)")
    print()
    print("INVENTED-AND-COLLIDING, top 40 by occurrence:")
    for r in invented[:40]:
        print(f"   [{r['klass']:9s}] {r['occurrences']:5d}x  {r['host']}")

    out = pathlib.Path(sys.argv[1]).with_name("adjudicated_ours.json")
    out.write_text(json.dumps({
        "intentional": sorted(r["host"] for r in intentional),
        "invented": [{"host": r["host"], "occurrences": r["occurrences"],
                      "klass": r["klass"]} for r in invented],
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
