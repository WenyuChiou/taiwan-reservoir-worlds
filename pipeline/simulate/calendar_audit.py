"""Rebuild the historical eligibility report and the immutable operator-week list."""
from __future__ import annotations

from datetime import date
from hashlib import sha256
import csv
import json
from pathlib import Path

from pipeline.period import BULLETINS, LAST, YEARS
from pipeline.simulate import checkpoints
from pipeline.simulate.retrospective import DAY, select_week, WINDOWS
from pipeline.simulate.segments import audit
from pipeline.simulate.rules import ROOT, MissingSource

FIXED = date(2021, 5, 25)
PICKS = ROOT / "data/annual/weeks.json"


def input_hashes():
    """Commit to all data and their source digests without hashing our own output."""
    inputs = {}
    with (ROOT / "data/PROVENANCE.csv").open(encoding="utf-8", newline="") as file:
        rows = csv.DictReader(file)
        for row in rows:
            name = row["path"]
            if name not in ("data/annual/shimen.csv", "data/annual/sources.csv") and not (
                name.startswith("data/history/shimen-") and name.endswith("-daily.csv")
            ):
                continue
            expected = ROOT / name
            if (expected.resolve().parent not in (ROOT / "data/history", ROOT / "data/annual")
                    or not expected.is_file()):
                raise MissingSource("Invalid input path")
            actual = sha256(expected.read_bytes()).hexdigest()
            if actual != row["sha256"]:
                raise MissingSource("Changed observations")
            item = inputs.setdefault(name, dict(sha256=actual, sources={}))
            if name.startswith("data/history/"):
                role = row["role"]
                if role in item["sources"]:
                    raise MissingSource("Duplicate daily source")
                item["sources"][role] = row["source_sha256"]
            else:
                item["sources"][row["source_sha256"]] = row["role"]
    expected = {f"data/history/shimen-{year}-daily.csv": 6 for year in YEARS}
    expected.update({f"data/annual/{name}.csv": 2 * len(BULLETINS) for name in ("shimen", "sources")})
    if inputs.keys() != expected.keys() or any(
            len(x["sources"]) != expected[key] for key, x in inputs.items()):
        raise MissingSource("Daily or annual data omitted")
    refs = checkpoints.read()
    inputs["data/annual/checkpoints.csv"] = dict(
        sha256=sha256(checkpoints.PATH.read_bytes()).hexdigest(),
        sources=sorted({p.digest for p in refs}))
    return inputs


def digest(obj):
    wire = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(wire.encode("utf-8")).hexdigest()


def choose(result):
    """Selection cannot silently drop an unsupported Monday from the comparison."""
    year = result.report["year"]
    lo, hi = WINDOWS[year]
    if not result.report["ok"]:
        return select_week(result)
    day = date(year, lo, 1)
    present = {item.observation.day for item in result.history}
    while day < date(year, hi + 1, 1):
        if day.weekday() == 0 and day not in present:
            return dict(year=year, date=None, reason=["missing_monday"])
        day += DAY
    return select_week(result)


def inspect():
    inputs = input_hashes()
    results = {r.report["year"]: r for r in audit(LAST)}
    picks = [choose(results[y]) for y in WINDOWS]
    fixed = results[FIXED.year]
    observed = {r.observation.day for r in fixed.history}
    eligible = all(FIXED + j * DAY in observed for j in range(7))
    picks.append(dict(year=FIXED.year, date=str(FIXED) if eligible else None, fixed=True,
                      reason=[] if eligible else (fixed.report["failures"] or ["missing_fixed_week"])))
    # Eligibility only. No inference about the availability of a decision-time input.
    selected = dict(version="shimen-weeks-v3", through=str(LAST), input_hash=digest(inputs),
                    support_hash=digest([r.report for r in results.values()]),
                    policy="lowest-opening-earliest-monday", weeks=picks)
    return results, inputs, selected


def verified():
    results, inputs, selected = inspect()
    if json.loads(PICKS.read_text(encoding="utf-8")) != selected:
        raise MissingSource("Operator-week selection or its source data changed")
    return results, inputs, selected
