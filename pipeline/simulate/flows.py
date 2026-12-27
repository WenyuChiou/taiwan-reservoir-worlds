"""Independent checks of like-for-like quantities in the operating bulletins.

All volumes are 10,000 m³. Run with python -m pipeline.simulate.flows.
Passing this check is necessary but insufficient to reconstruct a water level.
"""
from __future__ import annotations

from datetime import date
from fractions import Fraction
import json

from pipeline.period import FIRST
from .history import read_days
from .retrospective import DAY, accounts, number, relative, within
from .rules import MissingSource


def compare(year, observations, bulletin):
    """Preserve totals for diagnostics. Never project partial years to December."""
    obs = tuple(observations)
    first = date(year, 1, 1)
    days = (date(year + 1, 1, 1) - first).days
    if len(obs) > days or any(o.day != first + i * DAY for i, o in enumerate(obs)):
        raise MissingSource("Out of sequence or duplicate observations")
    if bulletin and bulletin.year != year:
        raise MissingSource("Different year on bulletin")
    failures = []
    if len(obs) != days:
        failures.append("partial")
    if not bulletin:
        failures.append("unpublished")
    elif bulletin.status not in ("nonpower_uses_only", "reported"):
        failures.append("worksheet_conflict")
    if any(o.power_release is not None and o.candidate_release is not None and
           o.power_release > o.candidate_release for o in obs):
        raise ValueError("Power exceeds total release")
    report = dict(year=year, days=len(obs), failures=failures, expected_days=days,
                  missing_rain_dates=[str(o.day) for o in obs if o.rain_mm is None],
                  missing_flow_dates=[str(o.day) for o in obs if o.inflow is None or
                                      o.power_release is None or o.candidate_release is None])
    if report["missing_flow_dates"]:
        failures.append("missing_flow")
    for key, column in (("inflow", "inflow"), ("power", "power_release"),
                        ("outflow", "candidate_release")):
        daily = [number(getattr(o, column)) for o in obs]
        if any(v is not None and v < 0 for v in daily):
            raise ValueError("Negative daily volume")
        total = sum(daily, Fraction()) if daily and None not in daily else None
        report[key] = float(total) if total is not None else None
        # Turbine discharge is already part of total release. The post-turbine
        # return, downstream diversions and irrigation do not leave the lake again.
        if key == "outflow":
            continue
        ref = getattr(bulletin, key) if bulletin else None
        report["annual_" + key] = float(ref) if ref is not None else None
        report[key + "_gap_pct"] = None
        if ref is None:
            if bulletin:
                failures.append("missing_annual_" + key)
        elif ref < 0:
            raise ValueError("Negative official volume")
        elif total is not None and len(obs) == days:
            report[key + "_gap_pct"] = relative(total, ref)
            if not within(total, ref):
                failures.append("annual_" + key)
    report["flows_ok"] = not failures
    return report


def audit_flows(through):
    annual = accounts()
    for year in range(FIRST.year, through.year + 1):
        stop = min(through, date(year, 12, 31))
        yield compare(year, read_days(date(year, 1, 1), stop), annual.get(year))


if __name__ == "__main__":
    from .calendar_audit import LAST

    print(json.dumps(list(audit_flows(LAST)), indent=2, allow_nan=False))
