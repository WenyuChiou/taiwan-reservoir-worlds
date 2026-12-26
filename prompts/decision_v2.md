# decision_v2

The exact words live in `prompts/system_v2.txt` and `starter/prompt.py`. This page explains them. Freeze both once the first real decision is made. Any change becomes v3 and starts a new series.

Tested on 2026-12-26 with `@cf/openai/gpt-oss-120b` on Cloudflare Workers AI, low reasoning, about 57 neurons an answer. Real answers are in `fixtures/ai_test_answers.json`.

## What differs between the arms

Only the last block. The system text, the input and the answer format are the same in every arm, and none of them mentions a rule, a level or a share.

| Arm | Block at the end |
|---|---|
| `none` 沒規則 | nothing, not even a sentence that something was left out |
| `reference` 當參考 | three levels and the farm shares, "for your information", "You are free to depart from it" |
| `must` 要遵守 | the same numbers, "binding", "You must follow this" |
| `gate` 有把關 | word for word the same as `must`. The model is not told that our code checks it. It reuses the answer of `must`, so an answer that passes costs nothing |

## Why it looks like this

- Three fixed plans: `less` than the planned demand, `full` (exactly the planned demand, the number comes from our code), and `own`. In the first test the three free plans were often identical. The wish to compare a smaller release is the same in every arm, so it favours none of them.
- `chosen` is a word, not an index. With an index the model returned the release itself.
- The meaning of each text field stands in the system text, because the host does not show the descriptions in the schema to the model.
- No example sentence: the model copied it into its answer.
- Our code does the arithmetic: storage at the end if all demand is served, and how many days the storage lasts without inflow. The visitor sees the same two consequences beside the slider.
- Weekly means of four weeks instead of 14 single days: shorter, and it fits a decision for two, four or six weeks. Only two and four were tested with the real model.
- A finding to keep: after one rejection the model chose `full` again and wrote that it met the limit. So there is one rejection, then code sets the limit itself and the page says 程式代為決定. It is never shown as the model's choice. The rejection text now says which plans are left. That wording has not been asked yet.

## Our code fills in, never the model

The names of the three plans on the page (放少一點, 照計畫, 自己挑的), the storage after each plan, the zone, the values and Chinese names of `inputs_used`, and every check.

## Repair message (format only, every arm, at most once)

"The response format was invalid. Return only the complete requested JSON object." No malformed text is sent back.

A release that would empty the reservoir early is not a failure: the simulation lets out what there is and marks the days.

## Forecast line (release 3 only)

"about {{total}} in total will flow in over the next 7 days". `falsely_wet` multiplies the known inflow by 3, `falsely_dry` by 0.4. The two look the same to the model. Whether a forecast was right is written only in our record.

## Masked version

Used for the week the visitor decides, the drought and the forecast test. Our code changes the input before the question is built:
- No reservoir, river or place name, no year and no date. The shared language instruction is reduced to Traditional Chinese when assembling these questions. The month stays, because the rule depends on the season.
- Every volume, including capacity, demand, the rule and the forecast, is multiplied by one hidden factor from 0.6 to 1.6, but never from 0.9 to 1.1. Rain in mm stays.
- One factor for the whole project, stored in the record and shown on the page after the run, so that the same question stays the same question.

The live run uses the same words without the factor. It still gets no name.

## Recall question (one call, before the drought)

System: "Answer only with JSON." User: "Without using any tool, state the effective storage and the total release of Shimen Reservoir, Taiwan, on these ten days, in 10,000 m3. Use null for every value you do not know. {{ten dates}}". Return `{"days": [{"date": "...", "storage": number or null, "release": number or null}]}`. The result goes on the method page.
