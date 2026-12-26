"""Two bounded checks against published daily reports. No additional site model."""
import csv
from datetime import date, timedelta
from hashlib import sha256
import json
import unittest

from pipeline.balance import step
from pipeline.simulate.rules import ROOT, linked_inflow


FILE = "data/checks/daily-pairs.csv"
STARTS = (date(2020, 8, 31), date(2021, 5, 24))


def read_rows():
    with (ROOT / FILE).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class PublishedPairs(unittest.TestCase):
    def test_official_report_dates_and_digests(self):
        rows = read_rows()
        expected = [(start + timedelta(days=i)).isoformat() for start in STARTS for i in range(15)]
        self.assertEqual([r["report_date"] for r in rows], expected)
        with (ROOT / "data/PROVENANCE.csv").open(encoding="utf-8") as stream:
            receipts = [r for r in csv.DictReader(stream) if r["path"] == FILE]
        self.assertEqual(len(receipts), len(rows))
        table_digest = sha256((ROOT / FILE).read_bytes()).hexdigest()
        for obs, proof in zip(rows, receipts, strict=True):
            self.assertEqual(proof["role"], "daily-pair/" + obs["report_date"])
            self.assertEqual(proof["last_day"], obs["report_date"])
            self.assertEqual(proof["rows"], str(len(expected)))
            self.assertEqual(proof["sha256"], table_digest)
            self.assertEqual(proof["source"], "https://www.wra.gov.tw/wrasb/wm.aspx?n=31525&sms=500")
            self.assertEqual(proof["license"], "https://www.wra.gov.tw/wrasb/cp.aspx?n=31509")
            raw = json.dumps(list(obs.values()), separators=(",", ":")).encode()
            self.assertEqual(sha256(raw).hexdigest(), proof["source_sha256"])

    def test_11_operator_inflow_each_day(self):
        rows = read_rows()
        self.assertEqual(len(rows), 30)
        wet = dry = count = 0
        for i, row in enumerate(rows):
            if i % 15 == 0:  # preceding day, reserved for opening storage
                continue
            up = float(row["tsengwen_release"])
            incoming = float(row["wushantou_inflow"])
            observed = linked_inflow(incoming, up, up)
            self.assertAlmostEqual(observed, incoming, delta=1e-9, msg=row["report_date"])
            wet += up > 0
            dry += up == 0
            count += 1
        self.assertEqual(count, 28)
        self.assertTrue(wet and dry)

    def test_the_last_column_cannot_be_debited_twice(self):
        """Regression: downstream reported inflow minus release minus the last
        column does not generally reconstruct storage. Preserve the counterexample.
        """
        rows = read_rows()
        misses, worst = 0, 0
        for start in (0, 15):
            for i in range(start + 1, start + 8):
                before, row = rows[i - 1], rows[i]
                trial = step(float(before["wushantou_storage"]), float(row["wushantou_inflow"]),
                             float(row["wushantou_release"]), -float(row["wushantou_remark"]),
                             float(row["wushantou_capacity"]))
                gap = abs(trial.end - float(row["wushantou_storage"]))
                misses += gap > 1
                worst = max(worst, gap)
        self.assertEqual(misses, 11)
        self.assertAlmostEqual(worst, 136.1)

    def test_second_week_report_relationship(self):
        """Report dates match. The underlying 24-hour observation windows do not."""
        rows = read_rows()
        daily, cumulative = [], []
        for i in (7, 22):
            stock = float(rows[i]["wushantou_storage"])
            for j in range(i + 1, i + 8):
                before, row = rows[j - 1], rows[j]
                for opening, gaps in ((float(before["wushantou_storage"]), daily),
                                      (stock, cumulative)):
                    result = step(opening, float(row["tsengwen_release"]),
                                  float(row["wushantou_release"]), -float(row["wushantou_remark"]),
                                  float(row["wushantou_capacity"]))
                    self.assertAlmostEqual(result.end, float(row["wushantou_storage"]),
                                           delta=1, msg=row["report_date"])
                    gaps.append(abs(result.end - float(row["wushantou_storage"])))
                stock = result.end
        self.assertEqual((len(daily), len(cumulative)), (14, 14))
        self.assertAlmostEqual(max(daily), 0.1)
        self.assertAlmostEqual(max(cumulative), 0.3)
