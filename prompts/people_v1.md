# people_v1: AI and people

Three small things that make the point of the site: it is fun to let a language model guess what people decide.

| Part | File | Calls |
|---|---|---|
| AI 猜你 | `guess_you_v1.txt`, `config/guess_you.json` | 8, one for each combination of three answers |
| AI 猜真人 | `guess_people_v1.txt` | Up to 4 weeks. Check dates with `python starter/ask_ai.py plan`. |
| 換一種想法 | `mind_v1.txt`, `minds/*.json` | 1 for each mind, 4 now |

The first 13 questions share one morning, 25 May 2021. The location and
year are omitted. Water volumes use a common multiplier. All three tasks
include the prior four weeks of releases. The future and the rule table
stay out of these prompts.

At least ten answers must be usable before any extra operator week is
considered. The [selection record](../data/annual/weeks.json) covers 2002,
2004 and 2015 as well. The first two lack a reliable storage reference.
For 23 March 2015 the prompt includes only the time of month and the
previous four weeks of rainfall, inflow and releases. No later reading
goes into the prompt. See [the decision calendar](../docs/decisions.md).
Report each difference separately. These examples cannot measure accuracy.

Tested on 2026-12-26 with a made-up reservoir, 12 calls, 22 to 78 neurons, about 31 on average. The four minds released 235, 235, 80 and 150: plain and loss aversion gave the same number, and that is shown as it is. The guesses for the visitor followed the answers in direction after one change of the wording (60 for "next month, no rain, change"). The sentences are sometimes clumsy. The first of the three questions was reworded after the last test.

A match is a game result. It cannot identify a personality or the motives of the people who worked at the reservoir. One morning cannot show which theory is right.
