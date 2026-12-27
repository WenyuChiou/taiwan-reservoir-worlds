"""Reconstruct intervals from published effective volumes, without inventing an hour.

A scalar and a range are different results. Ranges supplement the retrospective
display only. The decision clock, scalar week selection and its hashes are separate.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from fractions import Fraction as F
from itertools import pairwise
from math import ceil, floor
import json

from . import checkpoints
from .flows import compare
from .history import read_days
from .retrospective import DAY, MAX_RESIDUAL, accounts, number
from .rules import MissingSource, ROOT
from .segments import net

ADDITIONS = ROOT / "data/context/shimen-stock.csv"


def _between(d, left, right, offsets):
    """With one side absent, extrapolate only for a leave-one-day-out check."""
    if left is None or right is None:
        return offsets[left or right]
    weight = F((d - left).days, (right - left).days)
    return tuple(a + weight * (b - a) for a, b in zip(offsets[left], offsets[right]))


def _outcome(point, low, high):
    distance = max(F(), low - point.volume, point.volume - high)
    limit = min(300, point.volume / 10)
    return dict(day=str(point.day), low=float(low), high=float(high),
                min_error=float(distance), limit=float(limit),
                min_pct=float(100 * distance / point.volume) if point.volume else None,
                ok=distance <= limit)


def date_band(days, controls, book, pool):
    """One documented curve only. The historical ledger validates flows, never the offset."""
    checks, pairs, failures = [], [], []
    out = dict(bounds={}, checks=checks, pairs=pairs, failures=failures)
    annual = compare(book.year, days, book)
    failures.extend(annual["failures"])
    if pool <= 0 or pool != book.capacity or any(
            p.capacity is not None and p.capacity != pool for p in controls):
        failures.append("inconsistent_pool")
    if any(not p.day or p.day.year != book.year or p.kind != "dated" or
           p.volume is None or p.rate is not None for p in controls):
        raise MissingSource("Only same-year dated volumes belong in this band")
    if not controls:
        failures.append("no_checkpoint")
    if book.start is None or book.end is None:
        failures.append("no_annual_closure")
    if failures:
        return out

    # Translate each feasible daily opening back to a common origin using net
    # flow. No quantity from the bulletin determines this origin.
    total = F()
    prefix, observed = {}, {}
    for row in days:
        prefix[row.day], observed[row.day] = total, row
        total += net(row)
    if abs(book.end - book.start - total) > pool * MAX_RESIDUAL:
        failures.append("residual")
        return out
    grouped = defaultdict(list)
    for p in controls:
        grouped[p.day].append(p)
    keys = sorted(grouped)
    offsets = {}
    for d in keys:
        row = observed[d]
        lo = max(p.volume for p in grouped[d]) - number(row.inflow)
        hi = min(p.volume for p in grouped[d]) + number(row.candidate_release)
        if lo > hi:
            failures.append("conflicting_readings")
            return out
        offsets[d] = lo - prefix[d], hi - prefix[d]
    if len(keys) == 1:
        failures.append("only_one_date")
        checks.extend(dict(day=str(p.day), min_error=None, ok=None) for p in controls)
        return out

    # Withhold all values of one date together. In particular, never mix
    # another clock reading from the held-out day into its own prediction.
    for i, d in enumerate(keys):
        before = keys[i - 1] if i else None
        after = keys[i + 1] if i + 1 < len(keys) else None
        lo, hi = _between(d, before, after, offsets)
        low = lo + prefix[d] - number(observed[d].candidate_release)
        high = hi + prefix[d] + number(observed[d].inflow)
        checks.extend(_outcome(p, low, high) for p in grouped[d])
    if not all(c["ok"] for c in checks):
        failures.append("holdout")

    # Every possible endpoint combination must pass, even the widest pair.
    for a, b in pairwise(keys):
        largest = max(abs(x - y) for x in offsets[a] for y in offsets[b])
        pairs.append(dict(first=str(a), next_opening=str(b), max_residual=float(largest)))
        if largest > pool * MAX_RESIDUAL:
            failures.append("pair_residual")
    if failures:
        return out
    bounds = {}
    for a, b in pairwise(keys):
        for i in range((b - a).days + 1):
            d = a + i * DAY
            lo, hi = (q + prefix[d] for q in _between(d, a, b, offsets))
            if not 0 <= lo <= hi <= pool * F("1.05"):
                failures.append("stock_bounds")
                return out
            if i:
                # Round outwards to tenths. Never narrow the published band.
                bounds[str(d - DAY)] = [floor(lo * 10) / 10, ceil(hi * 10) / 10, float(pool)]
    out["bounds"] = bounds
    return out


def review(reports):
    """Return one explicit outcome per dated reference, including unsupported dates."""
    base = checkpoints.read()
    extra = checkpoints.read(ADDITIONS, entry=ADDITIONS)
    pools = [q for q in extra if q.kind == "pool" and q.issue == "2002-03-16"]
    times = [q for q in extra if q.day == date(2015, 3, 23) and q.kind == "timed"]
    lone = [q for q in extra if q.day == date(2006, 3, 2) and q.kind == "dated"]
    if len(extra) != 3 or any(len(group) != 1 for group in (pools, lone, times)):
        raise MissingSource("Missing dated follow-up")
    # This operating reference comes from the drought report, not its event
    # date. Do not assign a reading day to the unsynchronised table itself.
    volume = pools[0].capacity
    early = sorted((q for q in base if q.day and q.day.year == 2002), key=lambda q: q.day)
    book = accounts()[2002]
    band = date_band(tuple(read_days(date(2002, 1, 1), date(2002, 12, 31))), early, book, volume)
    exact = {row.observation.day: row for result in reports.values() for row in result.history}
    if any(str(d) in band["bounds"] for d in exact):
        raise MissingSource("Two methods assign different meanings to the same day")
    # The same-curve bulletin dates are calibrated only against each other.
    # All dated controls (including both clocks on 24 May) stay out of that sum.
    measured = {}
    for c in band["checks"]:
        if c["day"] in measured:
            raise MissingSource("Expected a single early observation per date")
        measured[c["day"]] = c
    records = []
    for q in sorted((q for q in base + extra if q.day), key=lambda q: (q.day, str(q.clock))):
        row = dict(day=str(q.day), time=q.clock.strftime("%H:%M") if q.clock else None,
                   published=q.publication.isoformat() if q.publication else None,
                   volume=float(q.volume), kind=q.kind, source=q.source, digest=q.digest,
                   reason=None, min_error=None, ok=None)
        if q.day in exact:
            target = exact[q.day]
            test = checkpoints.check(q, target)
            if q in times:
                # Both fields of this dated source are printed to hundredths.
                if q.rate is None or abs(q.volume * 100 - target.capacity * q.rate) > (
                        target.capacity + 100) / 200:
                    raise MissingSource("March observation disagrees with the operating capacity")
            if not test["ok"]:
                raise MissingSource(f"Independent observation failed on {q.day}")
            row.update(test, method="same_curve", time=row["time"])
        elif str(q.day) in measured and band["bounds"]:
            row.update(measured[str(q.day)], method="dated_bounds")
        else:
            reason = (band["failures"] if q.day.year == 2002 else
                      reports[q.day.year].report["failures"] or ["outside_curve"])
            row.update(method="unresolved", reason=reason)
        records.append(row)
    return dict(controls=records, band=band)


if __name__ == "__main__":
    from .calendar_audit import verified
    print(json.dumps(review(verified()[0]), indent=2, allow_nan=False))
