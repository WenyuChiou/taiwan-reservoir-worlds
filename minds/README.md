# Minds

One file is one way of thinking. The same morning, the same water, only the mind changes. Add a file and run the tests. A maintainer then asks the AI once, and the site will show one more head when it exists.

| Field | What goes in |
|---|---|
| `id` | file name without `.json`, letters only |
| `order` | place on the page |
| `name_zh`, `line_zh` | at most 6 and 20 characters. The line says how this person thinks, not what they release |
| `theory`, `theory_zh` | the theory in English, and one plain explanation in Chinese |
| `sources` | the original paper or a solid review, with DOI. Empty only for a mind without a theory. Read it before you write the prompt |
| `prompt` | two to five English sentences, second person. Describe how the person weighs things |
| `careful_zh` | what the page must not claim |

**Never put the answer into the prompt.** No number, no "release less" or "save water", no word that names a direction. `python -m unittest discover -s starter` refuses such a file. If two minds give the same answer, the page shows it.

A new mind costs one AI call for the drought morning. More events later cost one call for each mind and event. The budget is in `config/ai_budget.json`.

Ideas for later, each needs a source first: following what others do, planned behaviour, trust in a forecast, being held responsible.
