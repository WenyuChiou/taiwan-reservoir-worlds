"""Replay the two drought baselines and their separately reconciled operator record."""

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.simulate.history import baseline, read_days  # noqa: E402
from pipeline.simulate.rules import CASE, RULE_NOTE, Demand  # noqa: E402


def sample_scenario():
    cfg = CASE["example"]
    days = list(read_days(date(2020, 9, 1), date(2021, 7, 5)))
    capacities = {int(k): v for k, v in cfg["capacity"].items()}
    demand = {d.day: Demand(**cfg["demand"]) for d in days}
    residuals = {d.day: cfg["daily_adjustment"] for d in days}
    return days, cfg["start"], capacities, demand, residuals


def report(example=True):
    if example:
        sample = sample_scenario()
    else:
        from pipeline.llm.inputs import measured_inputs, START
        inputs = measured_inputs()
        sample = ([r for d, r in inputs.observations.items() if d >= START],
                  inputs.openings[START], inputs.capacity, inputs.plan, inputs.corrections)
    lines = {}
    for policy in ("rule", "full"):
        rows = baseline(*sample, policy)
        valid = [r for r in rows if not r["flood"]]
        lines[policy] = dict(days=len(rows), first=rows[0]["date"], last=rows[-1]["date"],
                             final=round(rows[-1]["end"], 5), flood_days=len(rows) - len(valid),
                             shortage_nonflood=round(sum(r["shortage"] for r in valid), 5),
                             spill=round(sum(r["spill"] for r in rows), 5),
                             worst_balance_error=max(abs(r["start"] + obs.inflow +
                                 r["adjustment"] + r["underflow"] - r["applied"] -
                                 r["spill"] - r["end"]) for obs, r in zip(sample[0], rows, strict=True)))
    if example:
        return dict(sample=True, note="樣本。實測入流，起點、容量、需求和修正量為示範設定。",
                    rule_note=RULE_NOTE, baselines=lines, annual_audit={})
    from pipeline.simulate.calendar_audit import verified
    from pipeline.llm.inputs import WEEK
    audit = {y: r.report for y, r in verified()[0].items()}
    actual = [inputs.operators[d.day] for d in sample[0]]
    if len(actual) != 308:
        raise ValueError("Incomplete operator comparison")
    return dict(sample=False, note="真人（推估）包含發電與洪水調節。回顧採修正版，換表不確定時蓄水留白。計畫依 2014 年用水試算。",
                rule_note=RULE_NOTE, baselines=lines, annual_audit=audit,
                start=inputs.openings[START], week_start=inputs.openings[WEEK],
                comparison=dict(days=len(actual), first=str(sample[0][0].day), last=str(sample[0][-1].day),
                                days_with_stock=sum(v["storage"] is not None for v in actual),
                                estimated_release=sum(v["release"] for v in actual),
                                final=actual[-1]["storage"]),
                chronology={str(d): v for d, v in inputs.sources_by_day.items()
                            if d >= START and (d == START or v != inputs.sources_by_day[d - timedelta(days=1)])})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--example", action="store_true", help="retain the illustrative initial conditions")
    print(json.dumps(report(cli.parse_args().example), ensure_ascii=False, indent=2))
