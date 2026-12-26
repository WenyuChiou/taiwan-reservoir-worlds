"""Audit the frozen daily calendar and compute two labelled scenario baselines."""

from datetime import date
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


def report():
    sample = sample_scenario()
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
    years = {}
    for year in range(2018, 2027):
        days = list(read_days(date(year, 1, 1), min(date(year, 12, 31), date(2026, 12, 25))))
        years[year] = dict(days=len(days), absent_inflow=sum(d.inflow is None for d in days),
                           missing_components=sum(d.candidate_release is None for d in days),
                           status="annual anchors unavailable", operator_replay_error=None)
    return dict(sample=True, note="樣本。實測入流，起點、容量、需求和修正量為示範設定。",
                rule_note=RULE_NOTE, baselines=lines, annual_audit=years)


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, indent=2))
