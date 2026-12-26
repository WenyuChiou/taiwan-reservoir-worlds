"""An accounting replay of the published observations, never an AI input.

All volumes here are ten thousand cubic metres. Keep exact fractions until the
display layer, including comparisons and the Monday selection. A published
closing stock is independent of our ability to replay the intervening year.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from .history import Observation, read_days
from .rules import ROOT, MissingSource

WINDOWS = {2002: (3, 7), 2004: (1, 6), 2015: (2, 6)}
LIMIT = Fraction(1, 200)
MAX_RESIDUAL = Fraction(1, 20)
DAY = timedelta(days=1)
ANNUAL = ROOT / "data/annual/shimen.csv"


def number(value):
    return None if value is None or value == "" else Fraction(str(value))


def within(measured, reference, limit=LIMIT):
    """Relative tolerance against the bulletin, with exact matching for zero."""
    return abs(measured - reference) <= abs(reference) * limit


def relative(measured, reference):
    if reference == 0:
        return 0 if measured == 0 else None
    return float((measured - reference) * 100 / reference)


@dataclass(frozen=True)
class Account:
    year: int
    start: Fraction | None
    inflow: Fraction | None
    loss: Fraction | None
    end: Fraction | None
    status: str
    capacity: Fraction
    effective_from: date
    source: str
    opening_source: str
    power: Fraction | None = None


@dataclass(frozen=True)
class Closure:
    observation: Observation
    opening: Fraction
    closing: Fraction
    capacity: Fraction

    @property
    def over(self):
        return self.closing > self.capacity


@dataclass(frozen=True)
class Replay:
    report: dict
    history: tuple[Closure, ...]


def accounts(path: Path = ANNUAL):
    rows = {}
    with path.open(encoding="utf-8", newline="") as f:
        for raw in csv.DictReader(f):
            year = int(raw["year"])
            cap = number(raw["effective_capacity"])
            if year in rows or cap is None or cap <= 0:
                raise ValueError("Duplicate year or unavailable capacity")
            values = [number(raw[k]) for k in ("start", "inflow", "loss", "end")]
            if any(v is not None and v < 0 for v in values):
                raise ValueError("Negative bulletin volume")
            if raw["opening_source"] == "previous_december_31":
                if year - 1 not in rows or values[0] is None or values[0] != rows[year - 1].end:
                    raise ValueError("Unverified opening stock")
            power = number(raw["power"])
            if power is not None and power < 0:
                raise ValueError("Negative generation release")
            rows[year] = Account(year, *values, raw["ops_status"], cap,
                                 date.fromisoformat(raw["effective_from"]), raw["ops_workbook"],
                                 raw["opening_source"], power)
    return rows


def capacity_series(rows):
    """A repeated survey is one value. Do not turn two values into an average."""
    timeline = {}
    for a in rows.values():
        start = a.effective_from
        if start in timeline and timeline[start] != a.capacity:
            # The interval is unknown. Do not discard unrelated surveys.
            timeline[start] = None
        else:
            timeline[start] = a.capacity
    return sorted(timeline.items(), reverse=True)


def at(timeline, day):
    return next((cap for start, cap in timeline if start <= day), None)


def replay_year(year, series, annual):
    obs = list(series)
    a = annual.get(year)
    failures = []
    summary = dict(year=year, days=len(obs), failures=failures, ok=False)
    start, stop = date(year, 1, 1), date(year + 1, 1, 1)
    count = (stop - start).days
    if any(o.day != start + i * DAY for i, o in enumerate(obs)) or len(obs) > count:
        raise ValueError("Daily calendar is out of order")
    if not a:
        failures.append("unpublished")
    if len(obs) != count:
        failures.append("partial")
    if a and a.status == "conflicting_sheets":
        failures.append("worksheet_conflict")
    if a and any(v is None for v in (a.start, a.end, a.inflow, a.loss)):
        failures.append("missing_anchor")
    gaps = [o.day.isoformat() for o in obs if o.inflow is None or o.candidate_release is None]
    if gaps:
        summary["missing_flow_dates"] = gaps
        failures.append("missing_flow")
    if any(v is not None and v < 0 for o in obs for v in (o.inflow, o.candidate_release)):
        failures.append("negative_flow")
    summary["missing_rain_dates"] = [o.day.isoformat() for o in obs if o.rain_mm is None]
    if failures:
        return Replay(summary, ())
    capacity = capacity_series(annual)
    caps = [at(capacity, o.day) for o in obs]
    if None in caps:
        failures.append("missing_capacity")
        return Replay(summary, ())
    incoming = sum(number(o.inflow) for o in obs)
    outgoing = sum(number(o.candidate_release) for o in obs)
    expected = a.start + a.inflow - a.end - a.loss
    gap = a.end - (a.start + incoming - outgoing)
    summary.update(opening_source=a.opening_source, inflow=float(incoming),
                   annual_inflow=float(a.inflow), outflow=float(outgoing),
                   implied_outflow=float(expected), inflow_gap_pct=relative(incoming, a.inflow),
                   outflow_gap_pct=relative(outgoing, expected), year_end_gap=float(gap),
                   year_end_capacity=float(caps[-1]), residual_pct=float(100 * abs(gap) / caps[-1]))
    prev = annual.get(year - 1)
    if prev and prev.end is not None:
        summary["join_gap"] = float(a.start - prev.end)
    if not within(incoming, a.inflow):
        failures.append("annual_inflow")
    if expected < 0 or not within(outgoing, expected):
        failures.append("annual_outflow")
    if abs(gap) > caps[-1] * MAX_RESIDUAL:
        failures.append("residual")
    correction = gap / count
    current = a.start
    steps, excess, abrupt = [], [], []
    accumulated = Fraction()
    largest = Fraction()
    for i, (o, cap) in enumerate(zip(obs, caps, strict=True), 1):
        flow = number(o.inflow) - number(o.candidate_release)
        closing = current + flow + correction
        accumulated += flow
        # Compare incremental accounting to the independent cumulative formula.
        expected_close = a.start + accumulated + i * gap / count
        largest = max(largest, abs(closing - expected_close))
        if min(current, closing) < 0 or max(current, closing) > cap * Fraction(105, 100):
            if "stock_bounds" not in failures:
                failures.append("stock_bounds")
                summary["first_bound_failure"] = str(o.day)
        if closing > cap:
            excess.append(str(o.day))
        if abs(closing - current) > cap * Fraction(3, 10):
            abrupt.append(str(o.day))
        steps.append(Closure(o, current, closing, cap))
        current = closing
    if abs(current - a.end) >= Fraction(1, 100) or largest >= Fraction(1, 100):
        failures.append("closure")
    summary.update(ok=not failures, over_capacity=excess, large_change=abrupt,
                   replay_max_error=float(largest), adjusted_end_error=float(current - a.end))
    # A failed replay is diagnostic only. Its daily storage must not reach the UI.
    if failures:
        return Replay(summary, ())
    summary.update(adjustment=float(correction), start=float(a.start), end=float(a.end))
    return Replay(summary, tuple(steps))


def select_week(result: Replay):
    """Choose among Monday mornings. Never examine the seven releases to break ties."""
    year = result.report["year"]
    lo, hi = WINDOWS[year]
    if not result.report["ok"] or not result.history:
        return dict(year=year, date=None, reason=result.report["failures"])
    candidates = [r for r in result.history if lo <= r.observation.day.month <= hi
                  and r.observation.day.weekday() == 0]
    if not candidates:
        raise MissingSource("No Monday in the fixed window")
    winner = min(candidates, key=lambda r: (r.opening, r.observation.day))
    return dict(year=year, date=winner.observation.day.isoformat(), candidates=len(candidates),
                opening_exact=str(winner.opening), window=[lo, hi])


def audit(through, folder=ROOT / "data/history", source=ANNUAL):
    yearbook = accounts(source)
    for year in range(2001, through.year + 1):
        end = min(through, date(year, 12, 31))
        yield replay_year(year, read_days(date(year, 1, 1), end, folder), yearbook)
