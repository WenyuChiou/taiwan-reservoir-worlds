"""Separate retrospective reconciliation from information known at decision time."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean
import csv
import math

from pipeline.balance import finite, step, trace
from .rules import ROOT, MissingSource, Demand, capacity_for, curve


@dataclass(frozen=True)
class Observation:
    day: date
    inflow: float | None
    rain_mm: float | None
    candidate_release: float | None  # components only, never approved by default
    power_release: float | None = None


def read_days(first: date, last: date, folder=ROOT / "data/history"):
    if first > last:
        raise ValueError("Reversed dates")
    expected = first
    for year in range(first.year, last.year + 1):
        with (folder / f"shimen-{year}-daily.csv").open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                day = date.fromisoformat(row["day"])
                if not first <= day <= last:
                    continue
                if day != expected:
                    raise MissingSource(f"Expected {expected}, received {day}")
                values = [row[k] for k in ("flood_sediment_kt", "power_kt", "direct_kt")]
                if any(int(v) < 0 for v in values if v):
                    raise ValueError(f"Negative release component on {day}")
                yield Observation(day, int(row["inflow_kt"]) / 10 if row["inflow_kt"] else None,
                                  float(row["rain_mm"]) if row["rain_mm"] else None,
                                  sum(map(int, values)) / 10 if all(values) else None,
                                  int(row['power_kt']) / 10 if row['power_kt'] else None)
                expected += timedelta(days=1)
    if expected != last + timedelta(days=1):
        raise MissingSource(f"Observations stop before {expected}")


@dataclass(frozen=True)
class Audit:
    year: int
    year_end_gap: float | None
    adjustment: float
    share: float | None
    status: str
    max_clip: float
    replay_gap: float | None
    available_on: date | None

    @property
    def usable(self):
        return self.status == "reconciled"


def reconcile(year, start, end, capacity, calendar_rows, *, definition_checked,
              published_on=None):
    """End-of-year closure alone does not validate the intervening daily levels.

    Keep negative and over-capacity intermediate values visible as failures.
    Do not let boundary clipping turn an impossible history into a match.
    """
    if definition_checked is not True:
        raise MissingSource("Release composition has not been independently checked")
    finite(start, capacity)
    if not 0 <= start <= capacity or capacity <= 0:
        raise ValueError("Invalid annual opening balance")
    days = list(calendar_rows)
    count = (date(year + 1, 1, 1) - date(year, 1, 1)).days
    if not 0 < len(days) <= count or (end is not None and len(days) != count):
        raise MissingSource("Daily source length does not match the annual comparison")
    for i, day in enumerate(days):
        if day.day != date(year, 1, 1) + timedelta(days=i):
            raise MissingSource("Daily source is incomplete or out of order")
        if day.inflow is None or day.candidate_release is None:
            raise MissingSource(f"Missing volume on {day.day}")
        finite(day.inflow, day.candidate_release)
    inflow = [day.inflow for day in days]
    releases = [day.candidate_release for day in days]
    gap = share = None
    if end is not None:
        finite(end)
        if not 0 <= end <= capacity:
            raise ValueError("Invalid annual closing balance")
        if published_on is None or published_on < days[-1].day:
            raise ValueError("Annual data needs a valid publication date")
        gap = end - (start + math.fsum(inflow) - math.fsum(releases))
        share = abs(gap) / capacity
    correction = 0.0 if gap is None else gap / count
    replay = list(trace(start, inflow, releases, [correction] * len(days), [capacity] * len(days)))
    clipping = max(x.overflow + x.underflow + x.unserved for x in replay)
    mismatch = None if end is None else replay[-1].end - end
    if gap is None:
        status = "unpublished"
    elif share > 0.05 or clipping > 1e-7 or abs(mismatch) >= 0.01:
        status = "mismatch"
    else:
        status = "reconciled"
    return Audit(year, gap, correction, share, status, clipping, mismatch, published_on), replay


def prior_adjustment(day: date, audits: list[Audit]) -> float:
    """Use only completed, reconciled and already published earlier years."""
    by_year = {}
    for audit in audits:
        if (audit.year < day.year and audit.usable and audit.available_on is not None
                and audit.available_on < day):
            if audit.year in by_year:
                raise ValueError("Ambiguous calibration year")
            by_year[audit.year] = audit.adjustment
    if not by_year:
        raise MissingSource("No eligible prior-year calibration")
    return fmean(by_year.values())


def feedback(first: date, last: date, observations):
    """Read only past inflow and rain, no release or observed storage."""
    if (last - first).days != 27:
        raise ValueError("Need exactly four prior weeks")
    dates = [first + timedelta(days=i) for i in range(28)]
    past = [observations.get(day) for day in dates]
    if any(r is None or r.day != d or r.inflow is None or r.rain_mm is None
           for d, r in zip(dates, past)):
        raise MissingSource("Missing or shifted observation in the four-week history")
    for r in past:
        finite(r.inflow, r.rain_mm)
        if r.inflow < 0 or r.rain_mm < 0:
            raise ValueError("Negative observation")
    return [r.inflow for r in past], [r.rain_mm for r in past]


def baseline(days, initial, capacity: dict[int, float], demand: dict[date, Demand],
             adjustments: dict[date, float], policy: str):
    """Decide every seven days, retaining one action through the period."""
    if policy not in ("rule", "full"):
        raise ValueError("Unknown baseline")
    result = []
    stock = initial
    for index, obs in enumerate(days):
        day = obs.day
        if result and day != date.fromisoformat(result[-1]["date"]) + timedelta(days=1):
            raise MissingSource("Baseline requires consecutive days")
        if obs.inflow is None or day not in demand or day not in adjustments:
            raise MissingSource(f"Incomplete inputs for {day}")
        cap = capacity_for(day, capacity)
        if index % 7 == 0:
            plan = demand[day]
            request = plan.baseline(stock, curve(day)) if policy == "rule" else plan.total
        v = step(stock, obs.inflow, request, adjustments[day], cap)
        result.append(dict(date=day.isoformat(), start=stock, requested=request, applied=v.applied,
                           spill=v.overflow, end=v.end, adjustment=adjustments[day],
                           shortage=max(0.0, demand[day].total - v.applied),
                           flood=obs.inflow >= 8640, underflow=v.underflow))
        stock = v.end
    return result
