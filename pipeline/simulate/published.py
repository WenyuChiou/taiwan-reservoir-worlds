"""Published modern annual data for the drought reconstruction.

Retrospective eligibility is independent of the information available on the
day a decision is made. Never pass a reconstructed closing stock into a prompt.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from math import fsum
from statistics import fmean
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


class AsOf:
    """Use only published, reconciled years with explicit opening and closing stocks."""

    def __init__(self, results, issues):
        self.accounts = accounts()
        self.issues = issues
        self.adjustments = {}
        with ANNUAL.open(encoding="utf-8", newline="") as src:
            self.rows = {int(r["year"]): r for r in csv.DictReader(src)}
        for y, issue in issues.items():
            report = results[y].report
            if y != issue.year or y != report["year"]:
                raise MissingSource("Publication belongs to another year")
            if not report["ok"]:
                continue
            if self.accounts[y].opening_source != "reported" or self.accounts[y].status != "reported":
                raise MissingSource("No explicit published stock and demand")
            self.adjustments[y] = report["adjustment"]

    def prior(self, day: date):
        # A calibration needs both the operating bulletin and its capacity audit.
        years = [y for y in sorted(self.adjustments) if y < day.year
                 and max(self.issues[y].operations, self.issues[y].capacity) < day]
        if not years:
            raise MissingSource("No verified adjustment published in time")
        return years

    def correction(self, day: date):
        return fmean(self.adjustments[y] for y in self.prior(day))

    def origin(self, day: date):
        year = day.year - 1
        if (year not in self.adjustments or self.issues[year].operations >= day
                or self.accounts[year].end is None):
            raise MissingSource("No prior December close published before start")
        # The only stock input is the prior December close. The daily lead-in
        # excludes today's observations and applies the correction valid each day.
        flows = list(read_days(date(day.year, 1, 1), day - DAY))
        if any(o.inflow is None or o.candidate_release is None for o in flows):
            raise MissingSource("Missing lead-in observations")
        return float(self.accounts[year].end) + fsum(
            o.inflow - o.candidate_release + self.correction(o.day) for o in flows)

    def sources(self, day: date):
        plans = [y for y in self.adjustments if y < day.year and self.issues[y].operations < day]
        caps = [y for y, issue in self.issues.items() if y < day.year
                and issue.capacity < day and self.accounts[y].effective_from <= day]
        if not plans or not caps:
            raise MissingSource("Missing prior demand plan or available capacity")
        return max(plans), max(caps)

    def values(self, day: date):
        plan_year, cap_year = self.sources(day)
        row = self.rows[plan_year]
        if not all(row.get(key) for key in ("domestic", "industry", "farm")):
            raise MissingSource("Missing demand category")
        plan = Demand.annual(float(row["domestic"]), float(row["industry"]), float(row["farm"]), day.year)
        return plan, float(self.accounts[cap_year].capacity), self.correction(day)


def calendar_data():
    results, _, choices = verified()
    if not all(results[y].report["ok"] for y in (2019, 2020, 2021)):
        raise MissingSource("The drought years and their opening must reconcile")
    for y in (2020, 2021):
        if results[y].report.get("join_gap") != 0:
            raise MissingSource("Annual balances do not join")
    return AsOf(results, announcements()), results, choices
