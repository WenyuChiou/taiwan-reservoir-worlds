# Minds

The four roles face the same morning. Only the way of thinking changes.

[Try a one-file proposal](../docs/add-a-mind.md) using
[cue.json](proposals/cue.json). Run the following command from the project root.

```sh
python run.py check-mind minds/proposals/cue.json
```

Only the four JSON files in this directory take part in the current
experiment. A proposal belongs one level deeper in `proposals/`. Adding or
editing an active file changes the inputs to the experiment. The site can
show a role only after its decision has been recorded.

| Field | How to write a proposal |
|---|---|
| `id` | Use lowercase English letters and match the filename without `.json`. Choose a new ID. |
| `order` | Use an integer after the active roles, starting at 5. |
| `name_zh`, `line_zh` | Give a distinct short name and a line about how the person thinks. Keep them within 6 and 20 characters. |
| `theory`, `theory_zh` | Name the theory in English and explain the idea in everyday Traditional Chinese. The existing plain role is the sole baseline without a theory. |
| `sources` | Include at least one object with a full `cite` and a DOI `url` starting with `https://doi.org/`. Prefer the original paper or a review. |
| `prompt` | Write 2 to 5 English sentences. Address the person with “you” or “your” in each sentence. Describe what they notice, weigh or remember. |
| `careful_zh` | Explain what a reader cannot conclude from an answer. |

Keep amounts, directions and preferred outcomes out of the prompt.
Use single-line strings without leading or trailing spaces. The checker
catches common leading words. A person still needs to read the role
against its source. If different roles choose the same amount, keep the tie.
