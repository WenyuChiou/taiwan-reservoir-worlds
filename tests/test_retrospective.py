"""Shimen-only annual reports and retrospective replay. No network."""
from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction as F
import csv
from pathlib import Path
import unittest
from xml.etree.ElementTree import fromstring

from pipeline.ingest.annual import amount, cells, operations, capacity
from pipeline.simulate.history import Observation
from pipeline.simulate.retrospective import (
    Account, accounts, capacity_series, at, replay_year, select_week, within,
)
from pipeline.ingest.shimen import sha256


def example():
    y = 2002
    book = Account(y, F(500), F(3650), F(0), F(500), "reported",
                   F(1000), date(y, 1, 1), "test", "reported")
    days = [Observation(date(y, 1, 1) + timedelta(i), 10, 0, 10) for i in range(365)]
    return {y: book}, days


class Annual(unittest.TestCase):
    def test_conflicting_capacity_affects_only_that_interval(self):
        records, _ = example()
        records[2003] = replace(records[2002], year=2003, capacity=F(999))
        records[2004] = replace(records[2002], year=2004, effective_from=date(2004, 2, 1))
        dates = capacity_series(records)
        self.assertIsNone(at(dates, date(2003, 12, 31)))
        self.assertEqual(at(dates, date(2004, 2, 1)), 1000)

    def test_inclusive_tolerance_and_zero(self):
        for d in (-1, 1):
            self.assertTrue(within(F(200 + d), F(200)))
            self.assertFalse(within(F(200) + F(1001, 1000) * d, F(200)))
        self.assertTrue(within(0, 0))
        self.assertFalse(within(F(1, 10000), 0))

    def test_residual_loss_and_overflow_boundaries(self):
        records, days = example()
        year = records[2002]
        for delta, expected in [(F(), True), (F(1, 1000), False)]:
            # Loss accounts for the annual discrepancy, while daily release
            # matches the implied comparison volume exactly.
            account = replace(year, end=F(450) - delta, loss=F(50) + delta)
            result = replay_year(2002, days, {2002: account})
            self.assertEqual(result.report["ok"], expected)
            self.assertEqual(result.report["outflow_gap_pct"], 0)
            self.assertEqual(bool(result.history), expected)
            account = replace(year, start=F(1050) + delta, end=F(1050) + delta)
            result = replay_year(2002, days, {2002: account})
            self.assertEqual(result.report["ok"], expected)
            self.assertEqual(len(result.report["over_capacity"]), 365)
            self.assertEqual(bool(result.history), expected)

    def test_repeated_cells_and_visible_precision(self):
        data = fromstring('<row xmlns:t="urn:oasis:names:tc:opendocument:xmlns:table:1.0">'
                          '<t:table-cell t:number-columns-repeated="3"/>'
                          '<t:table-cell><p>5,003.5®</p></t:table-cell></row>')
        row = cells(data)
        self.assertEqual(row[:3], ["", "", ""])
        self.assertEqual(amount(row[3]), F(10007, 2))
        self.assertIsNone(amount("…"))
        self.assertIsNone(amount("-"))
        with self.assertRaises(ValueError):
            amount("2,34")

    def test_legacy_header_uses_its_own_unit_and_category(self):
        hdr = [[], [], [], ["單位：百萬立方公尺"],
               ["入流量", "發電水量", "未經發電水量", "損耗水量", "存水量",
                "灌溉用水", "工業用水", "公共給水"]]
        v = operations(hdr, ["3.5", "9", "1", "0", "2.03", "1", "2", "3"])
        self.assertEqual((v["inflow"], v["power"], v["end"]), (350, 900, 203))
        self.assertEqual(v["ops_status"], "nonpower_uses_only")
        self.assertIsNone(v["start"])

    def test_capacity_is_effective_only_after_measurement_month(self):
        hdr = [[], [], [], [], ["設計", "最新施測", "最近完成庫容測量時間"],
               ["有效容量", "有效容量"], ["(萬立方公尺)", "(萬立方公尺)"]]
        row = capacity(hdr, ["1000", "998", "114.11"], 2025)
        self.assertEqual(row["effective_capacity"], 998)
        self.assertEqual(row["effective_from"], "2025-12-01")
        self.assertEqual(capacity(hdr, ["1000", "850", "113.00"], 2025)["effective_from"], "2025-01-01")
        with self.assertRaises(ValueError):
            capacity(hdr, ["1000", "900", "114.13"], 2025)

    def test_monday_tie_and_first_morning_before_release(self):
        records, obs = example()
        r = replay_year(2002, obs, records)
        self.assertEqual(select_week(r)["date"], "2002-03-04")
        obs[68] = replace(obs[68], candidate_release=15)
        obs[69] = replace(obs[69], candidate_release=5)
        r = replay_year(2002, obs, records)
        self.assertEqual(select_week(r)["date"], "2002-03-11")
        self.assertEqual(r.history[69].opening, F(495))

    def test_bad_years_reveal_neither_storage_nor_a_week(self):
        records, obs = example()
        for variant in (replace(records[2002], status="conflicting_sheets"),
                        replace(records[2002], end=None), replace(records[2002], inflow=F(3000))):
            out = replay_year(2002, obs, {2002: variant})
            self.assertFalse(out.history)
            self.assertIsNone(select_week(out)["date"])
        obs[28] = replace(obs[28], inflow=None)
        self.assertFalse(replay_year(2002, obs, records).history)

    def test_bounds_reject_impossible_intermediate_stock_even_if_annual_closes(self):
        records, obs = example()
        obs[0] = replace(obs[0], candidate_release=520)
        for i in range(1, 52):
            obs[i] = replace(obs[i], candidate_release=0)
        result = replay_year(2002, obs, records)
        self.assertEqual(result.report["failures"], ["stock_bounds"])
        self.assertFalse(result.history)

    def test_old_annual_diagnostics_are_reproducible(self):
        from pipeline.simulate.calendar_audit import LAST
        from pipeline.simulate.retrospective import audit
        results = {r.report["year"]: r for r in audit(LAST)}
        self.assertEqual(sum(r.report["days"] for r in results.values()), 9490)
        self.assertEqual([k for k, r in results.items() if r.report["ok"]],
                         [2003, 2004, 2007, 2008, 2016, 2017, 2019, 2020,
                          2021, 2022, 2023, 2025])
        for year, outcome in results.items():
            report = outcome.report
            if report["ok"]:
                self.assertEqual(len(outcome.history), report["days"])
                self.assertEqual(report["replay_max_error"], 0)
                self.assertEqual(outcome.history[-1].closing, accounts()[year].end)
            else:
                self.assertTrue(report["failures"])
                self.assertFalse(outcome.history)
        self.assertEqual(results[2002].report["first_bound_failure"], "2002-04-28")
        self.assertEqual(results[2015].report["failures"], ["annual_outflow"])
        self.assertEqual(results[2026].report["missing_flow_dates"],
                         ["2026-05-20", "2026-06-25", "2026-07-11"])

    def test_22_replay_every_year_and_pin_selections(self):
        from dataclasses import replace
        from pipeline.simulate.calendar_audit import verified, choose
        results, sources, selected = verified()
        self.assertEqual(len(sources), 29)
        self.assertEqual(sum(r.report["days"] for r in results.values()), 9490)
        self.assertEqual([r["date"] for r in selected["weeks"]],
                         [None, None, "2015-03-23", "2021-05-25"])
        self.assertEqual([y for y, r in results.items() if r.report["ok"]],
                         [2015, 2016, 2017, 2019, 2020, 2021, 2022, 2023, 2024, 2025])
        r = results[2015]
        no_first = replace(r, history=tuple(x for x in r.history if x.observation.day != date(2015, 2, 2)))
        self.assertEqual(choose(no_first)["reason"], ["missing_monday"])
        for year, entry in results.items():
            if entry.history and entry.report["spans"][-1]["anchor"] != "opening":
                self.assertEqual(entry.history[-1].closing, accounts()[year].end)

    def test_annual_sources_and_selection_anchors(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "data/annual/sources.csv").open(encoding="utf-8") as src:
            files = list(csv.DictReader(src))
        self.assertEqual(len(files), 50)
        self.assertEqual(len({s["sha256"] for s in files}), 50)
        self.assertEqual({(int(s["year"]), s["kind"]) for s in files},
                         {(y, k) for y in range(2001, 2026) for k in ("ops", "cap")})
        with (root / "data/PROVENANCE.csv").open(encoding="utf-8") as src:
            prov = [r for r in csv.DictReader(src) if r["path"].startswith("data/annual/")]
        for target in ("shimen.csv", "sources.csv"):
            part = [r for r in prov if r["path"] == "data/annual/" + target]
            self.assertEqual(len(part), 50)
            self.assertEqual({r["source_sha256"] for r in part}, {r["sha256"] for r in files})
            self.assertEqual({r["sha256"] for r in part}, {sha256(root / "data/annual" / target)})
        annual = accounts()
        self.assertEqual(annual[2002].start, 13296)
        self.assertEqual(annual[2002].inflow, 82345)
        self.assertIsNone(annual[2005].end)
        self.assertIsNone(annual[2006].start)
        self.assertEqual(annual[2020].end, F("13049.1"))
        self.assertEqual(annual[2021].end, F("19976.9"))
        caps = capacity_series(annual)
        self.assertEqual(at(caps, date(2025, 1, 1)), F("20457.2"))
        self.assertEqual(at(caps, date(2025, 12, 1)), F("20351.0"))
