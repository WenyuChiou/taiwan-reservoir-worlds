# starter

A small piece that already works, so that nobody has to find out the hard way what the model does. Standard library only, no key needed for the tests.

| File | What |
|---|---|
| `prompt.py` | builds the question, the rule limit, the rejection, and reads the answer |
| `ask_ai.py` | the only door to a real AI: budget, cache, ledger, one retry. `check-key`, `plan`, `budget`. With `send=outbox` it needs no key: open questions become files, `record` stores the answers |
| `people.py` | AI guesses you (8), AI guesses the operators (1), one question for each file in `minds/` (4), and the check for a new mind |
| `drought.py` | the 10 decision dates, the gate, and what happens when no call is left. Its water balance is a simple stand-in until the real simulation is here |
| `test_starter.py` | 25 tests with a fake server |
| `test_states.json` | two made-up reservoirs that the real model was tested with |

```
python -m unittest discover -s starter
python starter/ask_ai.py plan
```

Keep the limits, the ledger and the tests when you build on it.

`AI_LEDGER_DIR` names the folder of the ledger. If it is a clone with a branch `ai-ledger`, every call is pushed there at once. A run that stops is started again and goes on without asking twice.

## The road without a key

`ask(..., send=outbox)` sends nothing. The open questions become files in `outbox/`: `{"key", "part", "body"}`. Somebody who can reach the model posts each `body` unchanged and stores the reply with `ask_ai.py record KEY FILE`, under the same limits and in the same ledger. Of a reply only the model name, the usage and the first choice's `finish_reason` and `message.content` are kept. Raw reasoning is dropped. An error is not recorded and the question stays open.

Test runs with made-up answers use a temporary folder as `AI_LEDGER_DIR`. Every answer carries its source: `mock`, `outbox` or `key`. A cloned ledger refuses `mock`.
