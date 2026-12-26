"""Independent stock checks and reconstruction invariants."""
from dataclasses import replace
from datetime import date
from fractions import Fraction as F
import unittest

from pipeline.simulate.calendar_audit import LAST
from pipeline.simulate.checkpoints import read
from pipeline.simulate.history import read_days
from pipeline.simulate.retrospective import DAY, accounts, select_week
from pipeline.simulate.rules import MissingSource
from pipeline.simulate.segments import Span, audit, calculate, reconstruct


class WaterAccounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = {r.report["year"]: r for r in audit(LAST)}
        cls.annual = accounts()
        cls.points = read()

    def test_boundaries_and_holes(self):
        for year in (2002, 2003, 2004, 2018, 2026):
            r = self.series[year]
            self.assertFalse(r.report["ok"])
            self.assertFalse(r.history)
        self.assertIn("residual", self.series[2018].report["failures"])
        for year, first, last in ((2021, date(2021, 4, 15), date(2021, 5, 4)),
                                  (2022, date(2022, 1, 6), date(2022, 5, 24))):
            out = self.series[year]
            self.assertFalse(out.report["full"])
            self.assertNotIn("adjustment", out.report)
            days = {r.observation.day for r in out.history}
            self.assertIn(first - DAY, days)
            self.assertIn(last + DAY, days)
            self.assertFalse(any(first <= d <= last for d in days))
            self.assertEqual(out.report["supported_days"], 365 - (last - first).days - 1)
            self.assertNotEqual(out.history[0].capacity, out.history[-1].capacity)

    def test_old_opening_discrepancy_is_a_diagnostic_only(self):
        for year in (2002, 2003):
            rows = self.series[year].report["raw_checks"]
            self.assertTrue(rows)
            self.assertGreater(max(item["min_error"] for item in rows), 1000)
            self.assertFalse(self.series[year].history)
        self.assertEqual(self.series[2004].report["raw_checks"], [])

    def test_missing_pool_does_not_fabricate_support_or_remove_later_curves(self):
        partial = {y: a for y, a in self.annual.items() if y != 2018}
        for year in (2019, 2020, 2021):
            obs = tuple(read_days(date(year, 1, 1), date(year, 12, 31)))
            out = calculate(year, obs, partial, self.points)
            if year < 2021:
                self.assertFalse(out.history)
                self.assertIn("missing_pool_reference", out.report["failures"])
            else:
                self.assertEqual(out.history[0].observation.day, date(2021, 5, 5))
                self.assertIn("2021-04-14", out.report["unchecked"])
        r = self.series[2025]
        self.assertEqual(len(r.history), 365)
        self.assertEqual([z["ok"] for z in r.report["spans"][0]["checks"]], [True, True])

    def test_one_sided_segments_use_only_one_boundary(self):
        for year, side in ((2015, "closing"), (2021, "opening"), (2021, "closing")):
            part = next(q for q in self.series[year].report["spans"] if q["anchor"] == side)
            first, last = (date.fromisoformat(part[x]) for x in ("first", "last"))
            span = Span(first, last, F(str(part["capacity"])), side)
            obs = tuple(read_days(first, last))
            a = self.annual[year]
            before = reconstruct(span, obs, a)
            after = reconstruct(span, obs, replace(a, **{"start" if side == "closing" else "end": F(999)}))
            self.assertEqual(before, after)
            rows, report = before
            self.assertIsNone(report["comparable_residual"])
            self.assertEqual(report["adjustment"], 0)
            self.assertEqual(rows[0].opening if side == "opening" else rows[-1].closing,
                             a.start if side == "opening" else a.end)

    def test_2015_is_recovered_without_spreading_the_curve_change(self):
        r = self.series[2015]
        self.assertEqual(r.report["year_end_gap"], -700)
        self.assertEqual(r.history[0].observation.day, date(2015, 1, 28))
        self.assertEqual(r.history[-1].closing, F("13936.6"))
        self.assertEqual(select_week(r)["date"], "2015-03-23")
        self.assertEqual(select_week(r)["candidates"], 22)
        self.assertEqual(len(r.report["spans"][0]["checks"]), 9)
        self.assertIsNone(select_week(self.series[2004])["date"])

    def test_all_segments_and_replay(self):
        for year, entry in self.series.items():
            info = entry.report
            self.assertEqual(bool(entry.history), info["ok"])
            self.assertEqual(len(entry.history), info["supported_days"])
            if not entry.history:
                self.assertTrue(info["failures"])
                continue
            self.assertTrue(info["flows_ok"])
            self.assertLessEqual(info["residual_pct"], 5)
            self.assertEqual(info["replay_max_error"], 0)
            if info["full"]:
                self.assertEqual(info["adjusted_end_error"], 0)
                self.assertEqual(entry.history[0].opening, self.annual[year].start)
                self.assertEqual(entry.history[-1].closing, self.annual[year].end)
            for part in info["spans"]:
                if not part["failures"]:
                    self.assertTrue(part["checks"])
                    self.assertTrue(all(c["ok"] for c in part["checks"]))
            for row in entry.history:
                self.assertGreaterEqual(row.closing, 0)
                self.assertLessEqual(row.closing, F("1.05") * row.capacity)
                next_day = row.opening + F(str(row.observation.inflow)) - F(str(row.observation.candidate_release))
                self.assertAlmostEqual(float(row.closing - next_day), info.get("adjustment", 0), places=9)

    def test_exclusion_is_independent_of_the_stock_prediction(self):
        obs = tuple(read_days(date(2021, 1, 1), date(2021, 12, 31)))
        day = date(2021, 5, 19)
        for v in (F("2379.71"), F(1)):
            points = [replace(p, volume=v) if p.day == day else p for p in self.points]
            changed = calculate(2021, obs, self.annual, points)
            if v > 1:
                self.assertEqual(changed.history, self.series[2021].history)
            else:
                self.assertIn("holdout", changed.report["spans"][1]["failures"])
                self.assertEqual(changed.history[-1].observation.day, date(2021, 4, 14))
        changed = calculate(2021, obs, self.annual,
                            [p for p in self.points if p.day != date(2021, 5, 5)])
        self.assertIn("unsupported_edge", changed.report["spans"][1]["failures"])

    def test_independent_five_percent_check_and_pointless_year(self):
        year = 2020
        start, end = date(year, 1, 1), date(year, 12, 31)
        obs = tuple(read_days(start, end))
        part = Span(start, end, F(20000), "both")
        current = self.annual[year]
        raw_end = current.end - F(str(self.series[year].report["year_end_gap"]))
        reconstruct(part, obs, replace(current, end=raw_end + 1000))
        with self.assertRaises(MissingSource):
            reconstruct(part, obs, replace(current, end=raw_end + F("1000.01")))
        with self.assertRaises(MissingSource):
            reconstruct(part, obs[1:], current)
        with self.assertRaises(ValueError):
            Span(start + DAY, end, F(20000), "opening")
        no_check = calculate(year, obs, self.annual,
                             [p for p in self.points if not p.day or p.day.year != year])
        self.assertFalse(no_check.history)
        self.assertIn("no_checkpoint", no_check.report["failures"])
