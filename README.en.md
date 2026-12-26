# Taiwan Reservoir Worlds

[繁體中文](README.md)

**Can an AI guess what people will decide?**

Taiwan, the drought of 2021. The reservoir is at 10%. That morning, how much water would real people release, and how much would an AI?

![Design mock-up: the AI guesses your release first, then takes on another way of thinking](docs/images/mockup.png)

*Design mock-up. The reservoir, the numbers and the AI's words in the picture are samples, not records.*

> **Work in progress.** You can play the offline sample, switch the mind, and save a picture. The site is not live.

## How it will play

1. **The AI guesses you.** Answer three questions. A drop of water holds a sealed guess. Choose a daily release and open the drop. The operators’ release stays blank pending verification.
2. **Switch the mind.** The same morning and the same water, decided with four ways of thinking: just asked, loss aversion, habit, and threat and coping. The last three come with a theory and a paper.
3. **Watch it decide.** Every decision has a record: the numbers it read, the three plans it compared, and why. The same AI also runs under four kinds of rules, and in one of them code checks the answer and sends it back when it breaks the rule.

The site only plays results that were run and saved before. A visit never asks the AI anything.

The intended model is gpt-oss-120b. The example uses deterministic test answers.

## Try it now

Python 3.11 or newer. No packages, no key.

```
git clone https://github.com/WenyuChiou/taiwan-reservoir-worlds
cd taiwan-reservoir-worlds
python run.py setup
python run.py demo
python run.py test
```

`setup` checks the files. `demo` runs the offline drought and opens `web/dist/index.html`. You can also double-click that file. `test` runs both offline suites. The interface is in Traditional Chinese. On some systems, use `python3`.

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
- **No real model answers yet.** The example uses measured inflow and rainfall. Starting storage, demand, capacity, releases and model responses are samples.
- **The rule table awaits human verification.** See the [curve settings](config/rule_curves.json).
- In "switch the mind" an AI plays a way of thinking. It does not show what the people of 2021 thought, or which theory is right.
- "The AI guesses you" is a game, not a personality test. Your answers and your choice are not sent anywhere.

## Licences and sources

Code is [MIT](LICENSE), text and pictures are [CC BY 4.0](LICENSE-content.md), data keeps its own licences, see [DATA_LICENSES.md](DATA_LICENSES.md). To help, start with [CONTRIBUTING.md](CONTRIBUTING.md).

The idea of code that checks the answer and sends it back comes from the author's open-source framework [WAGF](https://github.com/WenyuChiou/WAGF).

Author: [Wenyu Chiou](https://wenyuchiou.github.io/)
