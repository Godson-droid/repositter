# RepoSitter package quickstart

The RepoSitter triage core is an installable Python package. The
core is deterministic and offline: no network, no API key, no
GitHub credential and no writes. It classifies an issue or pull
request title and body into bug, feature, question or docs, with
the signal scores and any question promotion evidence attached.

Five minutes, start to finish:

## 1. Install

From the repository (PyPI release pending, see status below):

```bash
python3 -m venv .venv
.venv/bin/pip install "git+https://github.com/Godson-droid/repositter.git"
```

Or from a local checkout, which also builds the same wheel:

```bash
.venv/bin/pip install .
```

The core has zero runtime dependencies. Python 3.11 or newer.

## 2. Classify from the command line

```bash
.venv/bin/repositter classify \
  --title "Crash on save" \
  --body "Traceback when saving a draft"
```

Output is JSON: category bug, suggested label bug, the signal
scores behind the verdict and the surface cell the item fell into.

Batch mode takes a JSON list of title and body objects, from a
file or stdin:

```bash
echo '[{"title": "How do I export?"}, {"title": "Please add support for CSV"}]' \
  | .venv/bin/repositter classify-file -
```

## 3. Classify from Python

```python
from repositter import classify_issue, classify_items

result = classify_issue("Crash on save", "Traceback when saving a draft")
result["category"]         # "bug"
result["suggested_label"]  # "bug"
result["signal_scores"]    # {"docs": 0, "feature": 0, "bug": 4, "question": 0}

results = classify_items([
    {"title": "How do I configure the relay?"},
    {"title": "docs: clarify the setup example"},
])
[r["category"] for r in results]  # ["question", "docs"]
```

An optional repository semantics profile learned from disjoint
maintainer labelled history can be passed as `profile=`; see
`repositter.taxonomy.build_semantics_profile`. Without a profile
the classifier uses text signals only, and any question promotion
record says exactly which route and counts produced it.

## 4. The full agent (optional)

The hosted demo and the repository run the full pipeline: OpenMinion
scan and memory, Portal Gemma classify with a Gemini hedge, quorum
dissent, and approval gated GitHub writes with read back
verification. That needs the agent extra and your own keys:

```bash
.venv/bin/pip install "repositter[agent] @ git+https://github.com/Godson-droid/repositter.git"
```

Then follow JUDGE.md in the repository for the one command own key
setup. Keys are read from the environment and never stored.

## Honest limits

The core is a deterministic signal classifier, not a model. On the
v13 fresh holdout it scored 89 of 160 correct (55.6 percent) with
the question intent guard confirmed against the legacy route; see
docs/BENCHMARK.md for frozen sets, baselines and the negative
versions published beside the wins. Fresh holdout generalisation
and feature recall remain weak. The package makes no network calls
and applies no labels; suggested labels are advice for a human or
for the approval gated agent pipeline.

## Package status, 19 Dec 2026

Version 0.2.0 built locally as wheel and sdist and install tested
in clean virtual environments (wheel and sdist, CLI and API, zero
dependencies pulled). The name repositter returned no existing
project on PyPI at check time. Not yet published to PyPI: that
needs a PyPI account with an API token and a licence decision for
the repository, neither of which is in place yet. Until then the
install route above is the supported one.

## Prepared copy for README and page

README, under Run it:

> Install the triage core as a package (offline, no key, no
> writes): `pip install "git+https://github.com/Godson-droid/repositter.git"`,
> then `repositter classify --title "Crash on save"` or
> `from repositter import classify_issue`. Five minute quickstart:
> docs/PACKAGE_QUICKSTART.md. The full OpenMinion and Portal agent
> is the optional `repositter[agent]` extra.

Page and dashboard, reusable tools line:

> Reusable tool: the RepoSitter triage core installs as a Python
> package with a CLI and API, deterministic and offline, no
> credentials. Quickstart in docs/PACKAGE_QUICKSTART.md; the full
> agent pipeline is an optional extra.
