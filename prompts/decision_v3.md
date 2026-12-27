# Decision format v3

The model receives the same water facts and rule wording for each case as in
[the previous design](decision_v2.md). Only the decision response changes.
The exact instructions are in [system_v3.txt](system_v3.txt). The model
returns [ten flat fields](../schemas/decision_output_v3.schema.json) in one
compact JSON object on one line. The full plan still serves the given demand.

The receipt keeps the flat response. The reader restores the three plans for
the simulation and saved records. A follow-up on a rejected plan uses the
actual flat answer. A decision snapshot uses the new version in its identity.
The player guesses, mind prompts, operator guesses and memory probe retain
their own formats.

The first trial is the single week without rule text. It must finish normally
and pass the format, release and usage checks before the other cases open.
After two truncated v3 decisions, the queue and new claims stop, including
after a restart. All attempts still count towards the same limits.
