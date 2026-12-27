"""Reconstruct only supported stretches of one operational volume curve.

Scalar estimates require verified same-curve published boundaries and
independent checks. See effective.py for ranges from dated observations
without a safe year boundary. They cannot stand in for a scalar opening.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from fractions import Fraction as F
import json

from . import checkpoints
from .flows import compare
from .history import read_days
from .retrospective import DAY, MAX_RESIDUAL, Closure, Replay, accounts, number
from .rules import MissingSource


@dataclass(frozen=True)
class Span:
    first: date
    last: date
    pool: F
    anchor: str  # opening, closing, or both

    def __post_init__(self):
        if (self.first > self.last or self.first.year != self.last.year or self.pool <= 0
                or self.anchor not in ("opening", "closing", "both")):
            raise ValueError("Invalid control interval")
        if self.anchor != "closing" and self.first != date(self.first.year, 1, 1):
            raise ValueError("No dated opening")
        if self.anchor != "opening" and self.last != date(self.last.year, 12, 31):
            raise ValueError("No dated closing")


def plan(year, points, annual):
    """Curated changes, not inferred breakpoints optimized against measured residuals."""
    jan, dec = date(year, 1, 1), date(year, 12, 31)

    def pool(label):
        entries = [p.capacity for p in points if p.capacity and p.issue == label]
        if len(entries) != 1:
            raise MissingSource(f"Missing or conflicting capacity reference {label}")
        return entries[0]

    if year == 2015:
        # Operating bulletin, note 13. The early January curve is not established.
        return [Span(date(2015, 1, 28), dec, pool("2015-06"), "closing")]
    if year in (2016, 2017):
        return [Span(jan, dec, pool("2017-10-25"), "both")]
    if year in (2019, 2020):
        return [Span(jan, dec, annual[2018].capacity, "both")] if 2018 in annual else []
    if year == 2021:
        before = [Span(jan, date(2021, 4, 14), annual[2018].capacity, "opening")] if 2018 in annual else []
        return before + [Span(date(2021, 5, 5), dec, pool("2021-08"), "closing")]
    if year == 2022:
        return [Span(jan, date(2022, 1, 5), pool("2021-08"), "opening"),
                Span(date(2022, 5, 25), dec, pool("survey-2021"), "closing")]
    if year in (2023, 2024, 2025):
        return [Span(jan, dec, pool("survey-2021"), "both")]
    return []


def net(o):
    return number(o.inflow) - number(o.candidate_release)


def reconstruct(span, obs, account):
    """One sided spans have no fitted drift. Fully bounded spans close exactly."""
    if (not obs or span.first != obs[0].day or span.last != obs[-1].day
            or account.year != span.first.year
            or any(o.day != span.first + DAY * i for i, o in enumerate(obs))):
        raise MissingSource("Incomplete segment")
    total = sum(map(net, obs), F())
    opening = account.end - total if span.anchor == "closing" else account.start
    residual = account.end - opening - total if span.anchor == "both" else None
    if residual is not None and abs(residual) > span.pool * MAX_RESIDUAL:
        raise MissingSource("Segment residual above 5%")
    adjustment = F() if residual is None else residual / len(obs)
    rows = []
    stock, accumulated, largest = opening, F(), F()
    for i, o in enumerate(obs, 1):
        closing = stock + net(o) + adjustment
        accumulated += net(o)
        expected = opening + accumulated + i * adjustment
        largest = max(largest, abs(closing - expected))
        rows.append(Closure(o, stock, closing, span.pool))
        stock = closing
    close_error = stock - account.end if span.anchor != "opening" else None
    if largest >= F("0.01") or (close_error is not None and abs(close_error) >= F("0.01")):
        raise MissingSource("Accounting replay failed")
    report = dict(first=str(span.first), last=str(span.last), anchor=span.anchor, capacity=float(span.pool),
                  start=float(opening), end=float(stock), adjustment=float(adjustment),
                  comparable_residual=None if residual is None else float(residual),
                  adjusted_end_error=None if close_error is None else float(close_error),
                  replay_max_error=float(largest))
    return rows, report


def exclusions(year):
    if 2002 <= year <= 2004:
        return "uncertain_early_curve"
    if 2007 <= year <= 2014:
        return "unconfirmed_operating_pool"
    if year == 2018:
        return "curve_change_without_boundary"
    return "unverified_curve"


def validate(span, obs, account, checks):
    rows, info = reconstruct(span, obs, account)
    by_day = {x.observation.day: x for x in rows}
    held = [checkpoints.check(p, by_day[p.day]) for p in checks if p.day in by_day]
    bounds = [str(x.observation.day) for x in rows if min(x.opening, x.closing) < 0
              or max(x.opening, x.closing) > span.pool * F("1.05")]
    failures = []
    if not held:
        failures.append("no_checkpoint")
    if any(not r["ok"] for r in held):
        failures.append("holdout")
    if bounds:
        failures.append("stock_bounds")
    info.update(failures=failures, checks=held, bound_failures=bounds)
    return (rows if not failures else []), info


def diagnostics(obs, account, checks):
    """Test even a rejected opening without returning a single reconstructed level."""
    if not account or account.start is None:
        return []
    raw, rows = account.start, []
    for day in obs:
        if day.inflow is None or day.candidate_release is None:
            break
        for p in checks:
            if day.day != p.day:
                continue
            low = raw - number(day.candidate_release)
            high = raw + number(day.inflow)
            distance = max(F(), low - p.volume, p.volume - high)
            rows.append(dict(day=str(day.day), observed=float(p.volume), time=str(p.clock) if p.clock else None,
                             raw_low=float(low), raw_high=float(high), min_error=float(distance)))
        raw += net(day)
    return rows


def calculate(year, obs, annual, points):
    a = annual.get(year)
    summary = compare(year, obs, a)
    failures = summary["failures"]
    checks = [x for x in points if x.day and x.day.year == year]
    summary.update(raw_checks=diagnostics(obs, a, checks), ok=False, full=False, supported_days=0, spans=[], unchecked=[],
                   over_capacity=[], large_change=[])
    if a is not None and (a.start is None or a.end is None):
        failures.append("missing_anchor")
    spans = plan(year, points, annual)
    if not spans:
        failures.append("missing_pool_reference" if year in (2019, 2020) else exclusions(year))
    if (a and a.start is not None and a.end is not None
            and len(obs) == summary["expected_days"] and not summary["missing_flow_dates"]):
        gap = a.end - a.start - sum(map(net, obs), F())
        summary.update(year_end_gap=float(gap), survey_capacity=float(a.capacity))
        prev = annual.get(year - 1)
        if prev and prev.end is not None:
            summary["join_gap"] = float(a.start - prev.end)
        # Without a same-curve full-pool reference this ratio is diagnostic only.
        end_cap = spans[-1].pool if spans else a.capacity
        summary.update(residual_pct=float(100 * abs(gap) / end_cap),
                       year_end_capacity=float(end_cap) if spans else None)
        if abs(gap) > end_cap * MAX_RESIDUAL:
            failures.append("residual")
    if failures:
        summary["unchecked"] = [str(p.day) for p in checks]
        return Replay(summary, ())
    kept = []
    tested = set()
    for span in spans:
        batch = [o for o in obs if span.first <= o.day <= span.last]
        rows, info = validate(span, batch, a, checks)
        if (span.anchor == "opening" and str(span.last) not in {x["day"] for x in info["checks"]}
                or span.anchor == "closing" and str(span.first) not in {x["day"] for x in info["checks"]}):
            info["failures"].append("unsupported_edge")
            rows = []
        summary["spans"].append(info)
        tested.update(x["day"] for x in info["checks"])
        kept.extend(rows)
    summary["unchecked"] = [str(p.day) for p in checks if str(p.day) not in tested]
    if not kept:
        failures.extend(sorted({x for span in summary["spans"] for x in span["failures"]}))
        return Replay(summary, ())
    if any(a.observation.day >= b.observation.day for a, b in zip(kept, kept[1:])):
        raise MissingSource("Overlapping or unsorted controls")
    full = len(kept) == len(obs) and len(spans) == 1 and spans[0].anchor == "both"
    valid = [part for part in summary["spans"] if not part["failures"]]
    summary.update(ok=True, full=full, supported_days=len(kept),
                   replay_max_error=max(x["replay_max_error"] for x in valid),
                   over_capacity=[str(r.observation.day) for r in kept if r.over],
                   large_change=[str(r.observation.day) for r in kept
                                 if abs(r.closing - r.opening) > r.capacity * F("0.3")])
    if full:
        for key in ("adjustment", "start", "end", "adjusted_end_error"):
            summary[key] = valid[0][key]
    return Replay(summary, tuple(kept))


def audit(through):
    annual, points = accounts(), checkpoints.read()
    for year in range(2001, through.year + 1):
        stop = min(through, date(year, 12, 31))
        yield calculate(year, tuple(read_days(date(year, 1, 1), stop)), annual, points)


if __name__ == "__main__":
    from .calendar_audit import LAST

    print(json.dumps([x.report for x in audit(LAST)], indent=2, allow_nan=False))
