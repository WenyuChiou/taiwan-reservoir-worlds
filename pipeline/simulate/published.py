"""Published modern annual data for the drought reconstruction.

Retrospective eligibility is independent of the information available on the
day a decision is made. Never pass a reconstructed closing stock into a prompt.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from math import fsum
from fractions import Fraction

from .checkpoints import LOCAL, read as read_checkpoints
import csv
import json

from pipeline.simulate.calendar_audit import verified
from pipeline.simulate.retrospective import ANNUAL, accounts
from pipeline.simulate.history import read_days
from pipeline.simulate.rules import ROOT, Demand, MissingSource

DAY = timedelta(days=1)
ANNOUNCEMENTS = ROOT / "config/announcements.json"


@dataclass(frozen=True)
class Bulletin:
    year: int
    operations: date
    capacity: date


def announcements():
    rows = json.loads(ANNOUNCEMENTS.read_text("utf-8"))["editions"]
    dates = {}
    for entry in rows:
        y = entry["year"]
        issue = Bulletin(y, date.fromisoformat(entry["operations"]), date.fromisoformat(entry["capacity"]))
        if y in dates or min(issue.operations, issue.capacity) <= date(y, 12, 31):
            raise MissingSource("Invalid annual publication calendar")
        dates[y] = issue
    if set(dates) != set(range(2016, 2021)):
        raise MissingSource("Missing publication dates")
    return dates


def cutoff(day):
    return datetime.combine(day, time(10, 15), LOCAL)


def issued_stock(day, references):
    """Select the last earlier, already published reading. No same-day lookahead."""
    known = [p for p in references if p.kind == "timed" and p.day < day
             and p.publication < cutoff(day) and p.observed < cutoff(day)]
    if not known:
        raise MissingSource("No eligible storage announcement")
    latest = max(p.observed for p in known)
    values = [p for p in known if p.observed == latest]
    if len(values) != 1 or values[0].day != day - DAY:
        raise MissingSource("Ambiguous or stale starting storage")
    return values[0]


def precision_supported(points):
    """Choose the finest displayed pool supported by every value in the intersection."""
    bounds = [p.interval() for p in points]
    if not bounds:
        raise MissingSource("No paired weekly readings")
    lo, hi = max(b[0] for b in bounds), min(b[1] for b in bounds)
    if lo > hi:
        raise MissingSource("Incompatible weekly reports")
    for unit in (100, 1000):
        a = (lo + Fraction(unit, 2)) // unit
        b = (hi + Fraction(unit, 2)) // unit
        if a == b and a > 0:
            return dict(pool=a * unit, precision=unit, lower=float(lo), upper=float(hi))
    raise MissingSource("Cannot infer a pool even to the nearest ten million cubic metres")


class AsOf:
    """Decision-time evidence is separate from calendar eligibility and the year-end fit."""

    def __init__(self):
        self.config = json.loads(ANNOUNCEMENTS.read_text("utf8"))
        self.issues = announcements()
        self.points = read_checkpoints()
        if self.config["cutoff"] != "10:15":
            raise MissingSource("Decision cutoff changed")
        # Demand is one fixed, attributed parameter. It has no storage or daily history.
        parameter = ANNUAL.with_name("demand.csv")
        with (ROOT / "data/PROVENANCE.csv").open(encoding="utf8", newline="") as src:
            hashes = [(row["sha256"], row["source_sha256"]) for row in csv.DictReader(src)
                      if row["path"] == "data/annual/demand.csv"]
        with parameter.open(encoding="utf8", newline="") as src:
            demand = list(csv.DictReader(src))
        ref = self.config["demand"]
        if (hashes != [(sha256(parameter.read_bytes()).hexdigest(), ref["workbook_sha256"])]
                or len(demand) != 1 or demand[0]["year"] != str(ref["year"])
                or demand[0]["reported_unit"] != "10k_m3"
                or demand[0]["workbook_sha256"] != ref["workbook_sha256"]):
            raise MissingSource("Unverified demand parameter")
        self.demand = demand[0]
        self.yearbook = accounts()
        with ANNUAL.with_name("sources.csv").open(encoding="utf8", newline="") as src:
            self.editions = {(int(r["year"]), r["kind"]): r["sha256"] for r in csv.DictReader(src)}
        pool = self.config["pool"]
        if pool["workbook_sha256"] != self.editions.get((pool["year"], "cap")):
            raise MissingSource("Unverified workbook edition")

    def plan(self, day):
        ref = self.config["demand"]
        year = ref["year"]
        issue = max(date.fromisoformat(ref["edition"]), date.fromisoformat(ref["announcement"]))
        if year >= day.year or issue >= day:
            raise MissingSource("No timely demand plan")
        row = self.demand
        if not all(row.get(key) for key in ("domestic", "industry", "farm")):
            raise MissingSource("Missing demand category")
        return Demand.annual(float(row["domestic"]), float(row["industry"]), float(row["farm"]), day.year)

    def pool(self, day):
        ref = self.config["pool"]
        y = ref["year"]
        if (self.issues[y].capacity >= day or date.fromisoformat(ref["edition"]) >= day
                or self.yearbook[y].effective_from > day):
            raise MissingSource("No eligible operating pool")
        # Weekly issue dates, without assuming an upload clock. Allow five
        # complete intervening days before using a pair of published cells.
        eligible = [d for d in self.config["pool_checks"] if date.fromisoformat(d) + 5 * DAY < day]
        if not eligible:
            return dict(pool=float(self.yearbook[y].capacity), capacity=y, reports=[])
        controls = [p for p in self.points if p.kind == "weekly" and str(p.day) in eligible]
        if sorted(str(p.day) for p in controls) != eligible:
            raise MissingSource("Missing or duplicated capacity reports")
        return dict(**precision_supported(controls), capacity=None, reports=eligible)

    def origin(self, day):
        if day == date(2021, 5, 25):
            return float(issued_stock(day, self.points).volume)
        if day != date(2020, 9, 1):
            raise MissingSource("No separate as-of origin")
        ref = self.config["lead_in"]
        observed = datetime.fromisoformat(ref["observed_tw"])
        published = datetime.fromisoformat(ref["published_tw"])
        if (observed.tzinfo != LOCAL or published.tzinfo != LOCAL or not observed <= published < cutoff(day)
                or observed.date() != date(2020, 8, 26) or not ref["source"].startswith("https://")):
            raise MissingSource("Lead-in was not available")
        # A midday reading includes part of that day's inflow. Count only
        # complete days and disclose the unknown afternoon. Do not fit any drift.
        flows = tuple(read_days(observed.date() + DAY, day - DAY))
        if any(o.inflow is None or o.candidate_release is None for o in flows):
            raise MissingSource("Missing lead-in observations")
        return float(ref["storage"]) + fsum(o.inflow - o.candidate_release for o in flows)

    def sources(self, day):
        return dict(plan=self.config["demand"]["year"], adjustment=[], **self.pool(day))

    def values(self, day):
        # All otherwise eligible calibration years have only later corrected
        # editions. Model observed flows without a fitted daily adjustment.
        return self.plan(day), self.pool(day)["pool"], 0.0


def calendar_data():
    results, _, choices = verified()
    if not all(results[y].report["flows_ok"] for y in (2020, 2021)):
        raise MissingSource("Ineligible daily flows")
    if not any(item.get("fixed") and item["date"] == "2021-05-25" for item in choices["weeks"]):
        raise MissingSource("Unverified game week")
    return AsOf(), results, choices
