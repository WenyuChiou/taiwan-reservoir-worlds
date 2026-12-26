"""Check provenance, precision, time semantics and the two independent filters."""
from dataclasses import replace
from datetime import date
from fractions import Fraction as F
from pathlib import Path
import csv
import tempfile
import unittest

from pipeline.simulate.checkpoints import PATH, check, parse, read
from pipeline.simulate.history import Observation
from pipeline.simulate.retrospective import Closure
from pipeline.simulate.rules import MissingSource


class CrossChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points = read()
        with PATH.open(encoding="utf8", newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_sources_and_independent_same_day_references(self):
        self.assertEqual(len({p.digest for p in self.points}), 62)
        self.assertEqual(sum(p.kind == "weekly" for p in self.points), 50)
        timed = [p for p in self.points if p.kind == "timed"]
        self.assertEqual([(p.observed.isoformat(), p.volume) for p in timed],
                         [("2021-05-24T14:00:00+08:00", 1722), ("2021-05-24T17:00:00+08:00", 1803),
                          ("2025-03-06T10:00:00+08:00", 17285)])
        self.assertTrue(all(p.observed is None for p in self.points if p.kind != "timed"))
        self.assertEqual(timed[1].publication.isoformat(), "2021-05-25T07:44:00+08:00")
        self.assertEqual(len([p for p in self.points if p.kind == "pool"]), 3)

    def test_metadata_cannot_assert_a_false_observation_time(self):
        raw = next(x for x in self.rows if x["kind"] == "timed")
        for edit in (dict(time_tw=""), dict(time_tw="15:30+09:00"), dict(storage="-1"),
                     dict(published_tw="2021-05-24T13:00+08:00"), dict(source_sha256=""),
                     dict(published_tw="2021-05-25T00:00"), dict(kind="dated"), dict(kind="pool")):
            with self.subTest(edit=edit), self.assertRaises(MissingSource):
                parse(dict(raw, **edit))
        week = next(x for x in self.rows if x["kind"] == "weekly")
        with self.assertRaises(MissingSource):
            parse(dict(week, time_tw="07:00"))

    def test_weekly_precision_second_constraint_and_receipt_role(self):
        week = next(x for x in self.rows if x["day"] == "2021-05-19")
        for edits in (dict(storage="2379.70"), dict(percent="11.70")):
            with self.subTest(edits=edits), self.assertRaises(MissingSource):
                parse(dict(week, **edits))
        p = parse(dict(week, capacity="19740.4"))
        row = Closure(Observation(p.day, 100, 0, 150), F(2400), F(2350), F("19740.4"))
        self.assertFalse(check(p, row)["ok"])
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "provenance.csv"
            original = (PATH.parent.parent / "PROVENANCE.csv").read_bytes()
            f.write_bytes(original.replace(b"check/timed/2021-05-24/1700", b"check/timed/2021-05-24/1715"))
            self.assertNotEqual(f.read_bytes(), original)
            with self.assertRaises(MissingSource):
                read(provenance=f)

    def test_approximate_report_preserves_unknown_observation_hour(self):
        point = next(p for p in self.points if p.kind == "approximate")
        self.assertIsNone(point.observed)
        self.assertEqual(point.publication.isoformat(), "2025-10-22T16:42:33+08:00")
        row = Closure(Observation(point.day, 100, 0, 150), F(19400), F(19350), F(20526))
        self.assertTrue(check(point, row)["ok"])
        self.assertFalse(check(point, replace(row, capacity=F(20100)))["ok"])

    def test_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "observations.csv"
            f.write_bytes(PATH.read_bytes().replace(b",1803,", b",2803,"))
            self.assertNotEqual(f.read_bytes(), PATH.read_bytes())
            with self.assertRaises(MissingSource):
                read(f)

    def test_capacity_is_constrained_by_both_rounded_cells(self):
        week = next(p for p in self.points if p.day == date(2021, 5, 19))
        a, b = week.interval()
        self.assertEqual(a, 100 * F("2379.65") / F("11.75"))
        self.assertEqual(b, 100 * F("2379.75") / F("11.65"))
        self.assertTrue(a < 20266 < b)
        with self.assertRaises(MissingSource):
            replace(week, rate=F(100)).interval()
        row = Closure(Observation(week.day, 100, 0, 150), F(2400), F(2350), F(20266))
        self.assertTrue(check(week, row)["ok"])
        self.assertFalse(check(week, replace(row, capacity=F("19740.4")))["ok"])

    def test_intraday_is_an_interval_and_both_limits_apply(self):
        p = next(x for x in self.points if x.kind == "timed")
        row = Closure(Observation(p.day, 150, 0, 60), F(1650), F(1740), F(20266))
        summary = check(p, row)
        self.assertEqual((summary["low"], summary["high"], summary["min_error"]), (1590, 1800, 0))
        self.assertNotEqual(float(row.closing), summary["observed"])
        for volume, edge in [(1500, 1650), (5000, 5300)]:
            sample = replace(p, volume=F(volume), rate=None)
            sample_day = replace(row, opening=F(edge + 60))
            self.assertTrue(check(sample, sample_day)["ok"])
            self.assertFalse(check(sample, replace(sample_day, opening=sample_day.opening + F(".001")))["ok"])
        self.assertEqual(check(replace(p, volume=F(1900)), row)["min_error"], 100)
        with self.assertRaises(MissingSource):
            check(replace(p, day=date(2021, 5, 25)), row)
