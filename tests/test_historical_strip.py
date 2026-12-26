"""The retrospective display must never imply a missing storage reading."""
import csv
from datetime import date
import hashlib
import json
import unittest

from scripts.history_data import event_day, strip, FIRST, FILE, ROOT


class HistoricalStrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = strip()

    def at(self, day):
        return self.series["rows"][(date.fromisoformat(day) - FIRST).days]

    def test_no_clipping_to_effective_capacity(self):
        row = self.at("2021-09-13")
        self.assertAlmostEqual(row[3], 20327.4)
        self.assertEqual(row[4], 20266)
        over = [r[3]/r[4] for r in self.series["rows"] if r[3] is not None and r[3] > r[4]]
        self.assertEqual(len(over), 254)
        self.assertLessEqual(max(over), 1.05)

    def test_gaps_crossings_and_coverage(self):
        rows = self.series["rows"]
        self.assertEqual(len(rows), 9490)
        self.assertEqual(sum(row[3] is not None for row in rows), 3467)
        self.assertEqual(sum(row[1] is None for row in rows), 3)
        self.assertEqual(sum(row[0] is None for row in rows), 6)
        self.assertTrue(all((r[3] is None) == (r[4] is None) for r in rows))
        self.assertEqual(self.at("2021-05-30")[:2], [95, 360.4])
        self.assertTrue(self.at("2025-12-31")[3])
        self.assertIsNone(self.at("2026-01-01")[3])
        for day in ("2002-05-13", "2003-01-10", "2004-02-02", "2015-01-01", "2021-04-30", "2022-02-01"):
            self.assertIsNone(self.at(day)[3])
            self.assertTrue(all(x is not None for x in self.at(day)[:3]))

        self.assertEqual(len(self.series["coverage"]["2021"]), 2)
        self.assertEqual(self.series["coverage"]["2020"][0]["count"], 1)
        for day in ("2015-04-08", "2021-05-05", "2024-10-31"):
            self.assertIsNotNone(self.at(day)[3])

    def test_announcement_effective_date_pause_and_peak_units(self):
        events = {e["date"]: e for e in self.series["events"]}
        self.assertIn("2014-12", events)
        self.assertNotIn("2014-12-01", events)
        self.assertEqual([e["date"] for e in events.values() if e["kind"] == "storm"],
                         ["2013-07-12", "2015-08-06", "2016-09-26", "2024-10-30"])
        self.assertEqual(events["2020-10-16"]["announced"], "2020-10-14")
        self.assertEqual(events["2020-10-14"]["kind"], "city")
        self.assertEqual(events["2015-04-08"]["pause"], "2015-05-05")
        self.assertEqual(events["2015-04-08"]["end"], "2015-05-12")
        storm = events["2024-10-30"]
        self.assertEqual((storm["peakIn"], storm["peakOut"]), (2588, 2579))
        for edit in [dict(sources=[]), dict(sources=[["link", "file:///stale"]]),
                     dict(end="2002-01-01"), dict(announced="2025-01-01"), dict(peakOut=-1)]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                event_day({**storm, **edit})

    def test_fact_links_are_stable(self):
        with (ROOT / "data/PROVENANCE.csv").open(encoding="utf8") as file:
            stored = {r["role"]: r["source_sha256"] for r in csv.DictReader(file) if r["path"] == FILE}
        actual = {}
        for event in self.series["events"]:
            day = event["date"]
            for i, (caption, url) in enumerate(event["sources"], 1):
                raw = json.dumps([day, caption, url], ensure_ascii=False, separators=(",", ":"))
                actual[f"fact/{day}/{i}"] = hashlib.sha256(raw.encode()).hexdigest()
        self.assertEqual(stored, actual)

    def test_weeks_never_move_to_make_room_for_an_answer(self):
        selected = {r["year"]: r["date"] for r in self.series["picks"]}
        self.assertEqual(selected, {2002: None, 2004: None, 2015: "2015-03-23", 2021: "2021-05-25"})

    def test_documented_weeks_follow_the_same_lock_as_the_strip(self):
        guide = (ROOT / "docs/history.md").read_text(encoding="utf8")
        lines = [line for line in guide.splitlines() if line.startswith("| 20")]
        choices = [tuple(cell.strip() for cell in line.split("|")[1:3]) for line in lines]
        expected = [(str(pick["year"]), pick["date"] or "未選週") for pick in self.series["picks"]]
        self.assertEqual(choices, expected)
