"""Advance the offline queue, or run the whole example in an isolated directory."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.llm.book import Book, digest
from pipeline.llm.inputs import audited_inputs, example_inputs, measured_inputs
from pipeline.llm.rounds import api, run_round, DRY
from pipeline.llm.site import files_for, write_files


def input_signature(inputs):
    return digest({"sources": inputs.source_hash, "mode": inputs.sample, "packages": {
        str(f.relative_to(ROOT).as_posix()): digest(f.read_text("utf-8"))
        for pattern in ("starter/*.py", "config/*.json", "minds/*.json", "prompts/*.txt",
                        "schemas/*.json", "pipeline/llm/*.py", "pipeline/simulate/*.py", "pipeline/balance.py",
                        "pipeline/period.py",
                        "scripts/ai_round.py")
        for f in sorted(ROOT.glob(pattern)) if not f.name.startswith("test_")}})


def execute(inputs, ledger, folder, *, fixture=None, stop_after=None, verbose=True, production=False):
    folder = Path(folder)
    if folder.is_relative_to(ledger.dir) or folder.resolve().is_relative_to(ledger.dir):
        raise api.Stop("The decision database must be outside the ledger")
    if fixture is not None and (not inputs.sample or ledger.shared):
        raise api.Stop("A test answerer cannot write to this ledger")
    folder.mkdir(parents=True, exist_ok=True)
    state = folder / "input.sha256"
    fingerprint = input_signature(inputs)
    if state.is_file():
        if state.read_text("ascii").strip() != fingerprint:
            raise api.Stop("Code or input changed. Do not issue a second batch")
    elif not ledger.shared:
        with state.open("x", encoding="ascii") as stream:
            stream.write(fingerprint + "\n")
    else:
        raise api.Stop("Restore the approved input fingerprint before issuing or resuming questions")
    book = Book(folder / "decisions.sqlite")
    batches = []
    try:
        while True:
            try:
                result = run_round(inputs, ledger, book)
            except api.Waiting:
                pending = ledger.open()
                if not pending:
                    raise api.Stop("No dispatchable question. Review the ledger")
                ledger.save()
                if fixture is None:
                    if verbose:
                        print(json.dumps(dict(status="waiting", open=[q["key"] for q in pending],
                                              calls=ledger.calls("r1"), neurons=ledger.neurons_today())))
                    return None, batches
                n = fixture(ledger)
                if n != len(pending) or not n:
                    raise api.Stop("Incomplete fixture round")
                batches.append(n)
                if stop_after is not None and len(batches) >= stop_after:
                    return None, batches
                continue
            files = files_for(inputs, result)
            write_files(files, folder / "site", production=production)
            if verbose:
                print(json.dumps(dict(status="ready", sample=inputs.sample,
                                      pilot=result["people"]["valid"], rounds=batches,
                                      calls=ledger.calls("r1"), neurons=ledger.neurons_today(),
                                      days={a: len(x["days"]) for a, x in result[DRY].items()},
                                      site=str(folder / "site")), ensure_ascii=False))
            return files, batches
    finally:
        book.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="detached offline exercise")
    parser.add_argument("--work", type=Path, help="directory for the offline exercise")
    parser.add_argument("--production", action="store_true", help="also require all public release checks")
    parser.add_argument("--measured", action="store_true", help="test the published calendar with fake answers")
    opts = parser.parse_args(argv)
    if opts.measured and not opts.mock:
        parser.error("--measured is for the offline --mock test only")
    if opts.mock:
        if opts.production:
            raise api.Stop("An offline example cannot be published")
        from pipeline.llm.example import fake_round
        name = "measured-example" if opts.measured else "demo"
        work = (opts.work or ROOT / "data/ai" / name).resolve()
        if any((path / ".git").exists() and (path / "ledger.jsonl").exists()
               for path in (work, *work.parents)):
            raise api.Stop("Keep examples away from the shared ledger")
        inputs = measured_inputs() if opts.measured else example_inputs()
        execute(inputs, api.Ledger(work / "questions"), work, fixture=fake_round)
        return 0
    if opts.work:
        raise api.Stop("--work is only for the offline example")
    required = ("RESERVOIR_INPUTS", "HIDDEN_FACTOR_FILE", "AI_LEDGER_DIR", "AI_LEDGER_SYNC")
    if not all(os.environ.get(k) for k in required):
        raise api.Stop("No audited annual data, multiplier or shared ledger. No questions created. Use --mock")
    manifest = Path(os.environ["RESERVOIR_INPUTS"]).resolve()
    inputs = audited_inputs(manifest, os.environ["HIDDEN_FACTOR_FILE"])
    ledger = api.Ledger(os.environ["AI_LEDGER_DIR"])
    if not ledger.shared or ledger.dir.is_relative_to(ROOT) or manifest.is_relative_to(ROOT):
        raise api.Stop("The shared ledger and evidence must be outside the public code tree")
    execute(inputs, ledger, manifest.parent / "locks" / "annual-3-attempts", production=opts.production)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (api.Stop, OSError, ValueError, KeyError, TypeError) as error:
        if isinstance(error, (api.Stop, ValueError)) and not isinstance(error, json.JSONDecodeError):
            print(f"STOP: {error}", file=sys.stderr)
        else:
            print("STOP: incomplete input; inspect the local manifest and ledger", file=sys.stderr)
        sys.exit(1)
