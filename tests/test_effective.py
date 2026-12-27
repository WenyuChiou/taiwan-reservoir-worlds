"""The release calendar, independently dated controls and gaps share one boundary."""
from datetime import date, timedelta
import unittest
from unittest.mock import patch

from pipeline.simulate import checkpoints
from pipeline.simulate.calendar_audit import verified
from pipeline.simulate.effective import review
from pipeline.simulate.rules import MissingSource
from scripts.history_data import strip, event_day


class HistoryScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.strip = strip()
        cls.reports, cls.inputs, cls.picks = verified()

    def test_only_current_dates_are_packaged(self):
        data = self.strip
        self.assertEqual((data["first"], data["last"]), ("2015-01-01", "2026-12-26"))
        self.assertEqual(set(self.reports), set(range(2015, 2027)))
        self.assertEqual(len(data["rows"]), 4378)
        self.assertEqual(data["rows"][-1], [10, 153.1, 93.1, None, None])
        self.assertNotIn("bounds", data)
        self.assertNotIn("band", review(self.reports))
        self.assertEqual(len(data["events"]), 10)
        for e in data["events"]:
            for key in ("date", "announced", "pause", "end"):
                if key in e:
                    self.assertLessEqual(data["first"], e[key])
                    self.assertLessEqual(e[key], data["last"])
        self.assertTrue(all(data["first"] <= r["day"] <= data["last"] for r in data["readings"]))
        for invalid in ({"date": "2014-12-31"}, {"announced": "2014-12-31"}):
            with self.assertRaises(ValueError):
                event_day({**data["events"][0], **invalid})

    def test_no_storage_or_capacity_in_any_gap(self):
        gaps = [("2015-01-01", "2015-01-27"), ("2018-01-01", "2018-12-31"),
                ("2021-04-15", "2021-05-04"), ("2022-01-06", "2022-05-24"),
                ("2026-01-01", "2026-12-26")]
        first = date.fromisoformat(self.strip["first"])
        for index, row in enumerate(self.strip["rows"]):
            stamp = str(first + timedelta(days=index))
            missing = any(lo <= stamp <= hi for lo, hi in gaps)
            self.assertEqual(row[3] is None, missing, stamp)
            self.assertEqual(row[4] is None, missing, stamp)

    def test_two_and_only_two_fixed_weeks(self):
        expected = ["2015-03-23", "2021-05-25"]
        for rows in (self.strip["picks"], self.picks["weeks"]):
            self.assertEqual([r["date"] for r in rows], expected)
        self.assertEqual(self.picks["weeks"][0]["candidates"], 22)
        self.assertEqual(self.picks["weeks"][0]["opening_exact"], "19799/5")
        self.assertEqual({p for p in self.inputs if p.startswith("data/history/")},
                         {f"data/history/shimen-{y}-daily.csv" for y in range(2015, 2027)})

    def test_every_reference_is_classified_once(self):
        checks = review(self.reports)["controls"]
        self.assertEqual(len(checks), len([p for p in checkpoints.read() if p.day]) + 1)
        self.assertEqual(len({(r["day"], r["time"]) for r in checks}), len(checks))
        self.assertTrue(all((r["min_error"] is None) == bool(r["reason"]) for r in checks))
        self.assertTrue(all(r["ok"] for r in checks if r["min_error"] is not None))
        self.assertEqual(sum(r["ok"] is True for r in checks), 48)
        self.assertEqual(max(r["min_error"] or 0 for r in checks), 227.7)
        self.assertEqual([(r["time"], r["volume"]) for r in checks if r["day"] == "2015-03-23"],
                         [("15:00", 4038.43)])
        self.assertEqual([r["volume"] for r in checks if r["day"] == "2021-05-24"], [1722, 1803])

    def test_supplementary_point_stays_mandatory(self):
        with patch.object(checkpoints, "read", side_effect=[checkpoints.read(), []]):
            with self.assertRaises(MissingSource):
                review(self.reports)
