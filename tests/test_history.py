"""Frozen-source checks. No network, cookies or API access required."""
import csv
from datetime import date, timedelta
from pathlib import Path
import unittest

from pipeline.ingest.shimen import FIELDS, LICENSE, Tables, integer, sha256

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "history"


def read(path):
    with path.open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


class History(unittest.TestCase):
    def test_21_monthly_matches_independent_transcription(self):
        # Published inflow totals in 1,000 cubic metres, not the parallel series
        # in the operations table. The last December is a partial month.
        expected = {
            2021: [28814, 17503, 15713, 13486, 29383, 154234, 319950, 349144,
                   127271, 217972, 56648, 35786],
            2026: [38654, 21151, 15963, 80908, 52843, 163194, 281270, 244624,
                   190061, 173641, 62815],
        }
        for year, values in expected.items():
            monthly = read(SNAPSHOT / f"shimen-{year}-monthly.csv")
            self.assertEqual([int(r["inflow_kt"]) for r in monthly[:len(values)]], values)
            rows = read(SNAPSHOT / f"shimen-{year}-daily.csv")
            for month, value in enumerate(values, 1):
                reported = [int(r["inflow_kt"]) for r in rows
                            if int(r["day"][5:7]) == month and r["inflow_kt"]]
                self.assertEqual(sum(reported), value)
        rows = read(SNAPSHOT / "shimen-2021-daily.csv")
        self.assertEqual([int(r["inflow_kt"]) for r in rows
                          if "2021-05-25" <= r["day"] <= "2021-06-04"],
                         [1636, 710, 551, 379, 435, 3604, 9831, 7555, 6812, 3840, 5853])

    def test_contiguous_calendar_without_filling(self):
        rows = [r for year in range(2001, 2027)
                for r in read(SNAPSHOT / f"shimen-{year}-daily.csv")]
        cursor = date(2001, 1, 1)
        for row in rows:
            self.assertEqual(row["day"], cursor.isoformat())
            self.assertEqual(tuple(row)[1:], FIELDS)
            cursor += timedelta(days=1)
        self.assertEqual(cursor, date(2026, 12, 26))
        self.assertEqual([r["day"] for r in rows if r["rain_mm"] == ""],
                         [f"{year}-02-29" for year in range(2004, 2025, 4)])
        self.assertEqual([r["day"] for r in rows if r["inflow_kt"] == ""],
                         ["2026-05-20", "2026-06-25", "2026-07-11"])
        self.assertEqual(integer("0"), 0)
        self.assertEqual(integer("1,015"), 1015)
        self.assertIsNone(integer(" "))
        for unexpected in ("X", "1,0", "0.1", "null", "--"):
            with self.assertRaises(ValueError):
                integer(unexpected)

    def test_inputs_have_stable_provenance(self):
        rows = read(ROOT / "data" / "PROVENANCE.csv")
        leap_audit = {r["role"]: r["missing_days"] for r in rows
                      if r["path"] == "data/history/shimen-2020-daily.csv"}
        self.assertEqual(leap_audit["audit/inflow/html"], "1")
        self.assertEqual(leap_audit["input/inflow/ods"], "0")
        paths = set()
        for r in rows:
            if not r["path"].startswith("data/history/"):
                continue
            path = ROOT / r["path"]
            self.assertEqual(sha256(path), r["sha256"])
            self.assertRegex(r["source_sha256"], "^[a-f0-9]{64}$")
            self.assertTrue(r["source"].startswith("https://web.wra.gov.tw/"))
            self.assertEqual(r["license"], LICENSE)
            self.assertEqual(len(read(path)), int(r["rows"]))
            paths.add(path)
        self.assertEqual(len(paths), 52)
        self.assertEqual(paths, set(SNAPSHOT.glob("*.csv")))

    def test_months_keep_every_reported_day(self):
        for year in range(2001, 2027):
            rows = read(SNAPSHOT / f"shimen-{year}-daily.csv")
            monthly = read(SNAPSHOT / f"shimen-{year}-monthly.csv")
            self.assertEqual(len(monthly), 12)
            for month, record in enumerate(monthly, 1):
                self.assertEqual(record["month"], f"{year}-{month:02}")
                total = sum(int(r["inflow_kt"]) for r in rows
                            if r["day"][:7] == record["month"] and r["inflow_kt"])
                self.assertEqual(total, int(record["inflow_kt"]))

    def test_html_excludes_forms_and_keeps_columns(self):
        t = Tables()
        t.feed('<input type=hidden value=x><table><tr><th>1</th>'
               '<td></td><td> <span>0</span> </td></tr></table>')
        self.assertEqual(t.tables, [[["1", "", "0"]]])
