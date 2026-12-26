# Taiwan Reservoir Worlds

[繁體中文](README.md)

**Can an AI guess what people will decide?**

Taiwan, the drought of 2021. The reservoir is at 10%. That morning, how much water would real people release, and how much would an AI?

![Design mock-up: the AI guesses your release first, then takes on another way of thinking](docs/images/mockup.png)

*Design mock-up. The reservoir, the numbers and the AI's words in the picture are samples, not records.*

> **Work in progress.** The site is not built yet. This repository starts with a small part that is written and tested: the questions for the AI, the limit on calls, four ways of thinking, and the run through the drought.

## How it will play

1. **The AI guesses you.** You answer three questions and the AI's guess is sealed in a drop of water. You choose a daily release, then open the guess. After that you see what the real operators did.
2. **Switch the mind.** The same morning and the same water, decided with four ways of thinking: just asked, loss aversion, habit, and threat and coping. The last three come with a theory and a paper.
3. **Watch it decide.** Every decision has a record: the numbers it read, the three plans it compared, and why. The same AI also runs under four kinds of rules, and in one of them code checks the answer and sends it back when it breaks the rule.

The site only plays results that were run and saved before. A visit never asks the AI anything.

The model is gpt-oss-120b, which has open weights.

## Try it now

Python 3.11 or newer. No packages, no key.

```
git clone https://github.com/WenyuChiou/taiwan-reservoir-worlds
cd taiwan-reservoir-worlds
python -m unittest discover -s starter
python starter/ask_ai.py plan
```

The third line runs the tests with a fake AI, the fourth lists how many AI calls are planned. Neither contacts an AI. On some computers `python` is called `python3`.

## Add a way of thinking

One file is one mind: a name, a theory, a source and a few sentences. The sentences say how this person thinks, never how much to release. See [minds/README.md](minds/README.md).

## What is here

| Folder | Content |
|---|---|
| `starter/` | the code that asks the AI, the limit on calls, the drought run, tests |
| `minds/` | four ways of thinking, one file each |
| `prompts/` | the exact words for the AI, and why they are written this way |
| `config/` | the limits, the three questions of the guessing game |
| `schemas/` | the format of a decision record |
| `fixtures/` | real AI answers about made-up reservoirs, used only to test the format |

## Please know

- **This is a simulation made as a showpiece.** It is not operating advice and not official water information. For that, see the [Water Resources Agency](https://www.wra.gov.tw/).
- **No water agency takes part in it or endorses it.**
- **The AI has not been run on real reservoir data yet.** All tests so far use made-up reservoirs.
- **Nobody has checked the rule-curve numbers against the gazette yet,** so they are not in here.
- In "switch the mind" an AI plays a way of thinking. It does not show what the people of 2021 thought, or which theory is right.
- "The AI guesses you" is a game, not a personality test. Your answers and your choice are not sent anywhere.

## Licences and sources

Code is [MIT](LICENSE), text and pictures are [CC BY 4.0](LICENSE-content.md), data keeps its own licences, see [DATA_LICENSES.md](DATA_LICENSES.md). To help, start with [CONTRIBUTING.md](CONTRIBUTING.md).

The idea of code that checks the answer and sends it back comes from the author's open-source framework [WAGF](https://github.com/WenyuChiou/WAGF).

Author: [Wenyu Chiou](https://wenyuchiou.github.io/)
