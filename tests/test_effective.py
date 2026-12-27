"""A daily water level requires more evidence than a verified discharge."""
from dataclasses import replace
from datetime import date
from fractions import Fraction as F
import unittest

from pipeline.simulate.calendar_audit import verified
from pipeline.simulate.checkpoints import read
from pipeline.simulate.history import read_days
from pipeline.simulate.retrospective import accounts
from pipeline.simulate.rules import MissingSource
from scripts.history_data import strip


class DatedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = tuple(read_days(date(2002, 1, 1), date(2002, 12, 31)))
        cls.controls = [p for p in read() if p.day and p.day.year == 2002]
        cls.book = accounts()[2002]

    def test_effective_band_is_distinct_from_a_point_or_a_gap(self):
        data = strip()
        bounds = data["bounds"]
        self.assertEqual((min(bounds), max(bounds), len(bounds)),
                         ("2002-02-23", "2002-05-19", 86))
        self.assertEqual(bounds["2002-05-17"], [399.7, 582.3, 23574])
        self.assertEqual(bounds["2002-05-19"], [698.2, 831.3, 23574])
        first = date.fromisoformat(data["first"])
        for day, (lo, hi, pool) in bounds.items():
            index = (date.fromisoformat(day) - first).days
            self.assertIsNone(data["rows"][index][3])
            self.assertTrue(0 <= lo <= hi <= 1.05 * pool)
        self.assertEqual([w["date"] for w in data["picks"]],
                         [None, None, "2015-03-23", "2021-05-25"])
        self.assertFalse(any(k.startswith(("2003", "2004", "2018")) for k in bounds))
        self.assertEqual([p["time"] for p in data["readings"] if p["day"] == "2021-05-24"],
                         ["14:00", "17:00"])
        self.assertEqual([p["volume"] for p in data["readings"] if p["day"] == "2015-03-23"],
                         [4038.43])
        self.assertEqual(next(p["kind"] for p in data["readings"] if p["day"] == "2003-01-10"),
                         "difference")

    def band(self, controls=None, days=None, book=None, pool=23574):
        from pipeline.simulate.effective import date_band
        return date_band(self.inputs if days is None else days,
                         self.controls if controls is None else controls,
                         self.book if book is None else book, F(pool))

    def test_yearly_baseline_cannot_set_the_offset(self):
        ref = self.band()
        moved = replace(self.book, start=self.book.start - 3000, end=self.book.end - 3000)
        self.assertEqual(self.band(book=moved), ref)
        self.assertFalse(self.band(controls=[])["bounds"])
        single = self.band(controls=self.controls[:1])
        self.assertFalse(single["bounds"])
        self.assertIsNone(single["checks"][0]["min_error"])
        for k in ("inflow", "power"):
            bad = replace(self.book, **{k: getattr(self.book, k) * 2})
            self.assertFalse(self.band(book=bad)["bounds"])
        self.assertFalse(self.band(book=replace(self.book, start=self.book.start + 1900))["bounds"])
        self.assertFalse(self.band(pool=21000)["bounds"])

    def test_each_holdout_uses_other_days_only(self):
        ref = self.band()
        self.assertEqual([p["min_error"] for p in ref["checks"]], [0, 0, 0])
        self.assertEqual([q["max_residual"] for q in ref["pairs"]], [439, 216.8])
        for i, target in enumerate(self.controls):
            displaced = replace(target, volume=target.volume + 1000)
            altered = [displaced if p == target else p for p in self.controls]
            bad = self.band(controls=altered)
            self.assertFalse(bad["bounds"])
            self.assertIn("holdout", bad["failures"])
            for k in ("low", "high"):
                self.assertEqual(ref["checks"][i][k], bad["checks"][i][k])
        twin = replace(self.controls[0], digest="f" * 64)
        rpt = self.band(controls=[twin, *self.controls])
        self.assertEqual(rpt["checks"][0]["low"], ref["checks"][0]["low"])
        self.assertEqual(rpt["checks"][1]["low"], ref["checks"][0]["low"])

    def test_invalid_controls_cannot_cross_a_curve_or_year(self):
        a, b, c = self.controls
        self.assertFalse(self.band(controls=[a, replace(b, capacity=20123), c])["bounds"])
        self.assertFalse(self.band(controls=[a, replace(b, volume=F(0)), c])["bounds"])
        self.assertFalse(self.band(controls=[a, replace(b, volume=F(5000)), c])["bounds"])
        self.assertFalse(self.band(days=self.inputs[:-1])["bounds"])
        with self.assertRaises(MissingSource):
            self.band(controls=[a, replace(c, day=date(2003, 1, 1))])

    def test_every_reference_is_classified_once(self):
        from pipeline.simulate.effective import review
        reports, _, _ = verified()
        out = review(reports)
        checks = out["controls"]
        isolated = [p for p in checks if p["day"] == "2006-03-02"]
        self.assertEqual([p["volume"] for p in isolated], [10812])
        self.assertEqual(isolated[0]["method"], "unresolved")
        self.assertIn("missing_anchor", isolated[0]["reason"])
        self.assertEqual(len(checks), len([p for p in read() if p.day]) + 2)
        self.assertTrue(all((r["min_error"] is None) == bool(r["reason"]) for r in checks))
        self.assertTrue(all(r["ok"] for r in checks if r["min_error"] is not None))
        self.assertEqual(max(r["min_error"] or 0 for r in checks), 227.7)
        self.assertEqual(len([r for r in checks if r["method"] == "dated_bounds"]), 3)
        self.assertEqual([r["time"] for r in checks if r["day"] == "2015-03-23"], ["15:00"])
