# Try a decision provider

**Start offline.** A fictional reservoir has 2,510 units in storage, receives
32 per day in the planning scenario, and faces daily demand of 235. Would the
answer change if a rule were mandatory? Compare three prompts with exactly the
same water. The last two include the same operating levels.

```sh
python run.py decide --decisions 3 --offline
python -m unittest tests.test_personal
```

The first command prints one choice each for `none`, `reference` and `must`.
It uses made-up answers in `.ledger/sample/`. Repeating it prints `cached`.
The test uses a fake HTTP responder and no account. It also checks transport
errors, an exhausted allocation, a refusal, a different model and a reply that
reflects a dummy value. The game never reads either trial directory.

## Write a one-file adapter

Check the model and host terms **before** testing whether you can share results.
Keep output private until the terms and attribution requirements are clear.
An adapter by itself cannot put a new model on the site.

Use [DecisionProvider](../pipeline/providers/__init__.py) in a separate Python
file. For example, save this as `pipeline/providers/local_example.py`.
Use a trusted file you wrote yourself. The contract runs Python code.

```python
from pipeline.providers import trial


class Example:
    id = "example"

    def __init__(self, ledger):
        self.provider = trial.Trial(ledger)

    def decide(self, request):
        return self.provider.decide(request)


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as path:
        trial.check(Example(trial.api.Ledger(path)))
```

```sh
python -m pipeline.providers.local_example
```

Replace the body of `decide` with a local responder for your model's **recorded
test fixture**. The request has the exact model, system and user messages,
output limit and JSON schema. Return a [Response](../pipeline/providers/__init__.py)
containing only the visible JSON answer, returned model, stop reason, elapsed
milliseconds and accounted neurons. Keep model-specific translation in your file.
Reject unknown usage or model identity. Do not return hidden reasoning.
The same `trial.check` runs against the built-in adapter in the tests.
It checks the successful path for three prompts and the chosen volume against
the fixture capacity. For another model's offline replies, use
`trial.check(your_fixture, model="the-model-in-the-recording")` and return the
recorded identity verbatim. A mismatch stops the test. This argument is
unavailable to the live command and built-in provider. Add tests for refusal, truncation and malformed data
for any new adapter. Live transport must go through [ask_ai.py](../starter/ask_ai.py).
There is no provider switch in the game.

## Optional personal experiment

The following command can use a network connection and an account's allowance.
Only use a **dedicated Workers Free account** with unused free allocation.
The client cannot see other usage or verify an account's plan. If unsure, keep
`--offline`. Review [pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/),
[model details](https://developers.cloudflare.com/workers-ai/models/gpt-oss-120b/)
and [the endpoint](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/)
first. The current integration has been tested here with a fake server only.

1. In your own checkout, copy the blank [template](../.env.example) to `.env`.
   Fill the two account fields locally as plain, unquoted values. Set
   `WORKERS_FREE_ONLY=yes` only if you have confirmed the condition above.
   Never share this file, your account details, or the contents of `.ledger/`.
2. Run `python run.py decide --decisions 3`. Use 1 or 2 to stop earlier.
   The only live route is Cloudflare's `@cf/openai/gpt-oss-120b`. This sends
   only the fictional problem. It does not send any visitor choices.
3. The three fixed prompts and responses stay under `.ledger/personal/`.
   The detached trial uses the existing monthly limit of 12 attempts and
   daily cutoff of 5,000 neurons, with a reservation before each request.
   The file records include a local-only flag even if a provider replied.
   A repeat reads the same ledger. Do not start a second copy or discard it
   to bypass a stop. If a request failed or was interrupted, keep the record
   and examine the status locally. The program never switches the model.

The first batch for the website has its own fixed inputs and separate outbox.
Neither of these personal commands can submit a question to that batch.
