# Contributing

A good first change is [a new way of thinking](docs/add-a-mind.md). Start
with one JSON file in `minds/proposals/`. Explain the theory and cite the
paper. Keep the choice open. A proposal should change what the role notices,
without prescribing a number, direction or winner.

## Work locally

Download the project, make a branch for the change and use Python 3.11 or
later. There are no required third-party Python packages for this loop.

```sh
python run.py setup
python run.py demo
python run.py test
```

- For a [new reservoir](docs/add-a-reservoir.md), bring the three input files,
  an explanation of units, and a reproducible check. For a [new provider](docs/add-a-model.md),
  supply a local fixture, test the adapter contract and review reuse terms.
  Avoid network calls in tests.
- For an interface change edit `web/src/` or `web/template.html`. Play the
  changed step at a narrow and a wide width. Check keyboard control, reduced
  motion and the flat view. Download the card if the change affects results.
- If the bundled example changes, start with an empty local build directory
  in a fresh checkout. Run the first two commands above, copy
  `web/dist/index.html` to `web/play.html`, then run the tests. Only a
  labelled offline example belongs in this file. Tests compare the program
  and replay data with a fresh run and check the record chains. Execution
  times may differ. Keep trial outputs, caches and raw responses out of Git.

## What to submit

For a large change, describe the idea in an issue first. A pull request
should explain what changes for a visitor, identify inputs and citations,
and list the checks you actually ran. Include a regression test for a fix.
Describe remaining gaps. An improvement to a chart should preserve unavailable
periods and distinguish measurements, estimates, simulations and sample output.

Only contribute material you have the right to share under the relevant
[licences](DATA_LICENSES.md). Include source URLs, retrieval dates, original
units, transformations and permitted uses. Do not include restricted data
from the disaster information portal (防災資訊網), copied news text, screenshots
of third-party reports, private account information, access credentials or
anyone's answers. The project does not accept changes that raise the model
budget. See [SECURITY.md](SECURITY.md) for confidential reports.
