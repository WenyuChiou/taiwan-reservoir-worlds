# Offline decisions

Run from the project root with Python 3.12 or later.

```sh
python -m unittest discover -s starter
python starter/ask_ai.py plan
python scripts/ai_round.py --mock
```

The example uses a temporary or local-only ledger, one deterministic fixture
per question, and the same daily stock calculation as the baselines.
`--work DIRECTORY` keeps a separate example and its SQLite records there.
A repeated command with unchanged inputs reuses the same answers and locks.
If the program or input changes, choose a fresh directory **for the example only**.

## Responsibilities

* `people.py` builds the eight visitor guesses, one operator guess and a question
  per mind. At least ten of the original thirteen answers must pass.
* `prompt.py` produces the common inputs. Only the last three arms see a curve.
* `drought.py` sets the ten dates. The gated arm uses the same first request as
  the binding arm and can return a violation once. The final ceiling is enforced
  by a local numeric check inspired by [WAGF](https://github.com/WenyuChiou/WAGF).
* `ask_ai.py` is the only interface. The first batch can only queue request files.
  A shared ledger must confirm a claim before a dispatch. Every attempt counts.
  Unfinished attempts block dispatch. A lost response never authorizes another try.
  Missing usage retains the full reservation. Only validated answer fields survive.
  A malformed answer is discarded, with a fixed repair instruction for decisions.
* `pipeline/llm` keeps snapshots, runs daily balances and signs each line with a
  chain of SHA-256 digests. These detect altered records against a known digest.
  They cannot establish when a historical model first saw the original data.

No visitor action calls any of these functions. The site reads saved results.
The offline example does not measure the behaviour of a language model.
