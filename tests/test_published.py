"""Dates, volume units and no-peek checks for the published Shimen calendar."""
from dataclasses import replace
from datetime import date
import json
from pathlib import Path
from pipeline.simulate.history import read_days
import tempfile
import unittest
from unittest.mock import patch

from pipeline.llm.book import Book
from pipeline.llm.example import fake_round
from pipeline.llm.inputs import (START, WEEK, ONE, END, earlier_week, measured_inputs,
                                 verify_readings, check_series)
from pipeline.llm.rounds import (ARMS, api, people, previous_operator_guesses,
                                 run_round)
from pipeline.simulate.published import calendar_data
from pipeline.simulate.rules import CURVES, MissingSource
from scripts.ai_round import execute


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = measured_inputs()

    def test_24_30_publication_boundaries_and_no_current_year_correction(self):
        asof, results, _ = calendar_data()
        self.assertAlmostEqual(self.inputs.openings[START], 9413.52)
        self.assertEqual(self.inputs.openings[WEEK], 1803)
        self.assertAlmostEqual(self.inputs.plan[WEEK].total, (44476.9 + 39298.9 + 1016.3) / 365)
        self.assertEqual(self.inputs.cap(START), 19740.4)
        self.assertEqual(self.inputs.cap(date(2021, 5, 10)), 19740.4)
        self.assertEqual(self.inputs.cap(date(2021, 5, 11)), 20000)
        self.assertEqual(self.inputs.cap(WEEK), 20300)
        self.assertEqual(self.inputs.cap(END), 20300)
        self.assertEqual(sum(r["storage"] is None for r in self.inputs.operators.values()), 20)
        for day, a in self.inputs.sources_by_day.items():
            self.assertLess(a["plan"], day.year)
            self.assertEqual(a["adjustment"], [])
            self.assertEqual(self.inputs.corrections[day], 0)
            self.assertTrue(all(date.fromisoformat(r) + 5 * ONE < day for r in a["reports"]))
            self.assertIsNotNone(self.inputs.operators[day]["release"])
        self.assertNotEqual(self.inputs.operators[WEEK - ONE]["storage"], asof.origin(WEEK))
        with self.assertRaises(MissingSource):
            asof.origin(date(2021, 4, 30))
        before = asof.origin(START)
        for y in (2016, 2017, 2019, 2020, 2021):
            asof.yearbook[y] = replace(asof.yearbook[y], end=1234)
        self.assertNotIn(2014, asof.yearbook)
        self.assertEqual(asof.demand["year"], "2014")
        self.assertEqual(asof.origin(START), before)
        self.assertEqual(asof.origin(WEEK), 1803)
        self.assertEqual(asof.plan(WEEK), self.inputs.plan[WEEK])
        self.assertNotIn(2018, [r.report["year"] for r in results.values() if r.report["full"]])

    def test_fixed_parameter_cannot_change_under_the_same_workbook_digest(self):
        from pipeline.simulate import published
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "demand.csv"
            sources = published.ANNUAL.with_name("sources.csv")
            file.with_name(sources.name).write_bytes(sources.read_bytes())
            original = published.ANNUAL.with_name(file.name).read_text(encoding="utf8")
            file.write_text(original.replace("44476.9", "44477.9"), encoding="utf8", newline="")
            with patch.object(published, "ANNUAL", file.with_name("shimen.csv")):
                with self.assertRaisesRegex(MissingSource, "demand parameter"):
                    published.AsOf()

    def test_24_time_cutoffs_and_no_partial_day_double_count(self):
        from pipeline.simulate.published import issued_stock, cutoff, precision_supported
        from pipeline.simulate.checkpoints import read
        from datetime import timedelta
        points = read()
        last = issued_stock(WEEK, points)
        self.assertEqual(last.observed.hour, 17)
        first = issued_stock(WEEK, [p for p in points if p != last])
        self.assertEqual(first.volume, 1722)
        same_day = replace(last, day=WEEK, clock=last.clock.replace(hour=9),
                           publication=cutoff(WEEK) - timedelta(minutes=1))
        late = replace(last, publication=cutoff(WEEK))
        self.assertEqual(issued_stock(WEEK, [first, late, same_day]), first)
        for invalid in ([same_day, late], [last, last]):
            with self.assertRaises(MissingSource):
                issued_stock(WEEK, invalid)
        may = [p for p in points if p.kind == "weekly" and date(2021, 5, 5) <= p.day < WEEK]
        bounds = precision_supported(may)
        self.assertEqual((bounds["pool"], bounds["precision"]), (20300, 100))
        for edge in (bounds["lower"], bounds["upper"]):
            self.assertEqual(round(100 * 1803 / edge, 1), 8.9)
        with self.assertRaises(MissingSource):
            precision_supported(may + [replace(may[0], volume=may[0].volume * 2)])
        with self.assertRaises(MissingSource):
            precision_supported([])
        asof, _, _ = calendar_data()
        with patch("pipeline.simulate.published.read_days", side_effect=AssertionError):
            self.assertEqual(asof.origin(WEEK), 1803)
        with patch("pipeline.simulate.published.read_days", wraps=read_days) as spy:
            self.assertAlmostEqual(asof.origin(START), 9413.52)
            spy.assert_called_once_with(date(2020, 8, 27), date(2020, 8, 31))
        asof.config["lead_in"]["published_tw"] = "2020-09-01T10:15+08:00"
        with self.assertRaises(MissingSource):
            asof.origin(START)
        asof.config["demand"]["edition"] = "2025-04-29"
        with self.assertRaises(MissingSource):
            asof.plan(START)

    def test_20_40_old_week_receives_only_past_observations(self):
        day = date(2015, 3, 23)
        with patch("pipeline.llm.inputs.check_series", wraps=check_series) as spy:
            prompt = earlier_week(day, 1.37)
        spy.assert_called_once_with(date(2015, 2, 23), date(2015, 3, 22))
        self.assertEqual(set(prompt), {"month", "period_days", "inflow_per_day_last_4_weeks",
                                      "rain_mm_last_4_weeks", "release_per_day_last_4_weeks"})
        self.assertEqual(prompt["release_per_day_last_4_weeks"], [243.077, 228.242, 176.436, 193.268])
        self.assertEqual(prompt["inflow_per_day_last_4_weeks"], [89.011, 63.705, 143.282, 72.375])
        self.assertEqual(prompt["rain_mm_last_4_weeks"], [12, 2, 27, 0])
        raw = people.text("guess_people_v1").lower() + json.dumps(prompt)
        for word in ("2015", "03-23", "reservoir name", "shimen", "shihmen", "taiwan",
                     "規線", "rule", "curve", "石門", "桃園", "停水", "停灌"):
            self.assertNotIn(word, raw)

    def test_text_receipts_work_on_crlf_and_detect_changed_json(self):
        from pipeline.llm.inputs import pinned, file_hash
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.json"
            file.write_bytes(b'{"a":1}\n')
            claim = dict(path="a.json", sha256=file_hash(file))
            file.write_bytes(b'{"a":1}\r\n')
            self.assertEqual(pinned(file.parent, claim), file.resolve())
            file.write_bytes(b'{"a":2}\r\n')
            with self.assertRaises(MissingSource):
                pinned(file.parent, claim)

    def test_both_independent_readings_must_match_the_table(self):
        a, b = {}, {"answer": {"unclear_cells": []}}
        for key, name in zip(("upper", "lower", "severe"), ("上限", "下限", "嚴重下限")):
            a[key] = [m[key] for m in CURVES["shihmen_2022"]["rows"]]
            b["answer"][name + "有效蓄水量"] = list(a[key])
        verify_readings(a, b)
        b["answer"]["嚴重下限有效蓄水量"][11] -= 1
        with self.assertRaises(MissingSource):
            verify_readings(a, b)

    def test_unusable_optional_answer_is_terminal_and_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            ledger = api.Ledger(folder / "questions")
            execute(self.inputs, ledger, folder, fixture=fake_round, verbose=False, stop_after=1)
            with self.assertRaises(api.Waiting):
                previous_operator_guesses(self.inputs, ledger)
            q = ledger.open()[0]
            api.claim(q["key"], ledger)
            api.record(q["key"], dict(model=api.BUDGET["model"], usage={"neurons": 20},
                       choices=[dict(finish_reason="stop", message=dict(content="{}"))]), ledger)
            for _ in range(2):
                rows = previous_operator_guesses(self.inputs, ledger)
                self.assertEqual(rows[0]["status"], "failed")
                self.assertIsNone(rows[0]["amount"])
                self.assertEqual(ledger.calls("r1"), 14)
                self.assertFalse(ledger.open())
            execute(self.inputs, ledger, folder, verbose=False)
            self.assertEqual(len(ledger.open()), 1)
            self.assertEqual(ledger.open()[0]["body"]["response_format"]["json_schema"]["name"], "decision_v3")
            self.assertNotIn(q["key"], [r["key"] for r in ledger.open()])
            self.assertEqual(ledger.calls("r1"), 14)

    def test_reserve_first_then_mask_and_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = api.Ledger(tmp)
            for i in range(26):
                ledger.write(dict(id=str(i), key=f"{i:064x}", part="r1", at=api.now().isoformat(),
                                  status="failed", neurons=1))
            self.assertEqual([r["status"] for r in previous_operator_guesses(self.inputs, ledger)],
                             ["budget"])
            self.assertEqual(ledger.open(), [])

    def test_13_first_then_one_then_core_in_restarted_offline_run(self):
        with tempfile.TemporaryDirectory() as tmp, patch("socket.socket.connect", side_effect=AssertionError):
            path = Path(tmp)
            ledger = api.Ledger(path / "questions")
            result, batches = execute(self.inputs, ledger, path, fixture=fake_round,
                                      verbose=False, stop_after=1)
            self.assertIsNone(result)
            self.assertEqual(batches, [13])
            self.assertEqual(ledger.calls("r1"), 13)
            book = Book(path / "decisions.sqlite")
            try:
                with self.assertRaises(api.Waiting):
                    run_round(self.inputs, ledger, book)
                self.assertEqual(book.db.execute("SELECT count(*) FROM snapshot").fetchone()[0], 0)
            finally:
                book.close()
            self.assertEqual(len(ledger.open()), 1)
            q = ledger.open()[0]
            self.assertEqual(q["body"]["messages"][0]["content"], people.text("guess_people_v1"))
            self.assertNotIn("storage_now", q["body"]["messages"][1]["content"])
            result, batches = execute(self.inputs, ledger, path, fixture=fake_round, verbose=False)
            self.assertEqual(batches[:4], [1, 1, 3, 3])
            self.assertEqual(len({r["key"] for r in ledger.rows()}), ledger.calls("r1"))
            self.assertLessEqual(ledger.calls("r1"), 60)
            self.assertLessEqual(ledger.neurons_today(), 5000)
            previous = result["people/2021-05-25.json"]["earlier_weeks"]
            self.assertEqual([v["status"] for v in previous], ["ok"])
            self.assertTrue(previous[0]["receipt"]["test_only"])
            self.assertTrue(all(page["sample"] for page in result.values()))
            comp = result["choose/2021-05-25.json"]["comparison"]
            self.assertAlmostEqual(comp["release"], 170.45714285714286)
            self.assertTrue(comp["estimated"])
            season = result["policy/drought_2020_21.json"]
            self.assertEqual(len(season["comparison"]), 308)
            for arm in ARMS:
                self.assertEqual(len(season["arms"][arm]["days"]), 308)
            again, empty = execute(self.inputs, ledger, path, fixture=lambda _: self.fail("repeat"), verbose=False)
            self.assertEqual((again, empty), (result, []))
