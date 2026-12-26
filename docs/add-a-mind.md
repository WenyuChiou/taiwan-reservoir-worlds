# Add a way of thinking

Copy [the cue example](../minds/proposals/cue.json) under
`minds/proposals/` and change one role. Start by testing the supplied example.

```sh
python run.py check-mind minds/proposals/cue.json
```

`OK cue` means the file passed a local format and wording check. Nobody has
asked a model to play this role. The four active roles and their records stay
unchanged. A visitor never triggers a request.

## Read the paper, then write the role

The example draws on [Gigerenzer and Goldstein (1996)](https://doi.org/10.1037/0033-295X.103.4.650).
A person can compare alternatives by checking cues in order and stopping
when one separates the alternatives. The role describes that search process.
It leaves the water decision open. It is a prompt inspired by a paper.
It neither implements the paper's algorithm nor identifies anyone's motives.

1. Save your file with a distinct lowercase name, for example
   `minds/proposals/context.json`. Set the internal ID to `context`.
2. Follow the [field guide](../minds/README.md). Write original Chinese
   labels and an English role. Cite a paper you have read. State the main
   limitation in everyday language.
3. Run `python run.py check-mind minds/proposals/context.json` and
   `python run.py test`. Submit just your proposal and describe the
   judgement process you intended to change.

Read the prompt aloud with both a wet and a dry morning in mind. Could the
same words reasonably support either decision? “You put the city ahead of every farm”
sets a priority in advance, even if a word filter misses it. A reviewer must check the paper,
the DOI and implied instructions. The offline checks do not follow links.
The example remains a proposal until a separate experiment is approved and
its actual result is available. Identical outcomes are valid results.
