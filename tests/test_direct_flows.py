"""Regression checks on the daily/annual crosswalk, independent of storage."""
import csv
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path

from pipeline.simulate.flows import audit_flows, compare
from pipeline.simulate.history import read_days, Observation
from pipeline.simulate.retrospective import accounts
from pipeline.simulate.rules import MissingSource


class DailyComponents(unittest.TestCase):
    def test_negative_component_hidden_by_larger_releases(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "shimen-2021-daily.csv"
            with path.open("w", encoding="utf-8", newline="") as f:
                rows = csv.writer(f)
                rows.writerow(["day", "inflow_kt", "power_kt", "flood_sediment_kt", "direct_kt", "rain_mm"])
                rows.writerow(["2021-01-01", 0, 80, -1, 5, 0])
            on = date(2021, 1, 1)
            with self.assertRaisesRegex(ValueError, "Negative"):
                list(read_days(on, on, Path(td)))


class DirectComparisons(unittest.TestCase):
    def setUp(self):
        self.report = replace(accounts()[2003], inflow=F(200), power=F(200))
        self.series = [Observation(date(2003, 1, 1) + timedelta(days=i), 0, 0, 0, 0)
                       for i in range(365)]

    def test_tolerance_independent_and_inclusive(self):
        for incoming, generation, expected in [(199, 201, []), (201.1, 201, ["annual_inflow"]),
                                                (199, 198.9, ["annual_power"])]:
            self.series[0] = replace(self.series[0], inflow=incoming, power_release=generation,
                                     candidate_release=300, rain_mm=None)
            report = compare(2003, self.series, self.report)
            self.assertEqual(report["failures"], expected)
            self.assertEqual(report["outflow"], 300)
            self.assertEqual(report["missing_rain_dates"], ["2003-01-01"])

    def test_explicit_zero_is_different_from_unavailable(self):
        ref = replace(self.report, inflow=0, power=0)
        self.assertTrue(compare(2003, self.series, ref)["flows_ok"])
        self.assertIn("missing_annual_power",
                      compare(2003, self.series, replace(ref, power=None))["failures"])
        self.series[3] = replace(self.series[3], power_release=0.1, candidate_release=0.1)
        mismatch = compare(2003, self.series, ref)
        self.assertFalse(mismatch["flows_ok"])
        self.assertIsNone(mismatch["power_gap_pct"])

    def test_comparison_never_uses_a_storage_difference(self):
        self.series[0] = replace(self.series[0], inflow=200, candidate_release=212, power_release=200)
        a = compare(2003, self.series, self.report)
        b = compare(2003, self.series, replace(self.report, start=None, end=F(20000)))
        self.assertTrue(a["flows_ok"])
        self.assertEqual(a, b)

    def test_partial_data_and_unmatched_bulletins(self):
        leap = replace(self.report, year=2004, inflow=0, power=0)
        obs = [replace(o, day=date(2004, 1, 1)+timedelta(days=i))
               for i, o in enumerate(self.series)]
        self.assertEqual(compare(2004, obs, leap)["failures"], ["partial"])
        with self.assertRaises(MissingSource):
            compare(2004, obs[1:], leap)
        with self.assertRaises(MissingSource):
            compare(2004, obs, self.report)
        self.series[2] = replace(self.series[2], power_release=None, candidate_release=None)
        missing = compare(2003, self.series, self.report)
        self.assertIsNone(missing["power"])
        self.assertIsNone(missing["outflow"])
        self.assertEqual(missing["missing_flow_dates"], ["2003-01-03"])
        self.assertIn("missing_flow", missing["failures"])

    def test_rounding_and_actual_bulletins(self):
        from pipeline.simulate.calendar_audit import LAST
        by_year = {row["year"]: row for row in audit_flows(LAST)}
        self.assertEqual(sum(row["days"] for row in by_year.values()), 9490)
        self.assertEqual([y for y, row in by_year.items() if not row["flows_ok"]],
                         [2001, 2005, 2009, 2013, 2014, 2026])
        self.assertEqual(by_year[2002]["power"], 54494.1)
        self.assertIn("worksheet_conflict", by_year[2005]["failures"])
        self.assertEqual(by_year[2013]["failures"], ["annual_power"])
        self.assertIn("missing_annual_power", by_year[2014]["failures"])
        self.assertAlmostEqual(by_year[2015]["inflow_gap_pct"], -0.464, places=3)
        self.assertEqual(by_year[2025]["outflow"], 108933.5)
        self.assertIsNone(by_year[2026]["inflow_gap_pct"])
        self.assertEqual(len(by_year[2026]["missing_flow_dates"]), 3)
