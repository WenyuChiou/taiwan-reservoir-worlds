"""Dates, volume units and no-peek checks for the published Shimen calendar."""
from dataclasses import replace
from datetime import date
import json
from pathlib import Path
from statistics import fmean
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
        self.assertEqual(asof.prior(date(2020, 5, 1)), [2016, 2017])
        self.assertEqual(asof.prior(date(2020, 5, 2)), [2016, 2017, 2019])
        self.assertEqual(asof.sources(date(2021, 4, 30)), (2019, 2019))
        self.assertEqual(asof.sources(date(2021, 5, 1)), (2020, 2019))
        self.assertEqual(asof.prior(date(2021, 6, 4)), [2016, 2017, 2019])
        self.assertEqual(asof.prior(date(2021, 6, 5)), [2016, 2017, 2019, 2020])
        self.assertNotIn(2018, asof.adjustments)
        with self.assertRaises(MissingSource):
            asof.origin(date(2021, 4, 30))
        self.assertAlmostEqual(self.inputs.openings[START], 9222.997047184172)
        self.assertAlmostEqual(self.inputs.openings[WEEK], 1647.019245452504)
        self.assertAlmostEqual(self.inputs.plan[WEEK].total, (21758 + 37153.3 + 935.5) / 365)
        self.assertEqual(self.inputs.cap(WEEK), 19690.2)
        self.assertEqual(self.inputs.cap(END), 19774.1)
        for day, a in self.inputs.sources_by_day.items():
            self.assertLess(asof.issues[a["plan"]].operations, day)
            self.assertLess(asof.issues[a["capacity"]].capacity, day)
            self.assertTrue(all(y < day.year and results[y].report["ok"] for y in a["adjustment"]))
            self.assertAlmostEqual(self.inputs.corrections[day],
                                   fmean(results[y].report["adjustment"] for y in a["adjustment"]))
        before = asof.origin(START)
        asof.accounts[2020] = replace(asof.accounts[2020], end=1234)
        asof.adjustments[2020] = 1234567
        self.assertEqual(asof.origin(START), before)
        self.assertAlmostEqual(asof.origin(WEEK), self.inputs.openings[WEEK] + 1234 - 13049.1)

    def test_20_40_old_week_receives_only_past_observations(self):
        day = date(2004, 2, 2)
        with patch("pipeline.llm.inputs.check_series", wraps=check_series) as spy:
            prompt = earlier_week(day, 1.37)
        spy.assert_called_once_with(date(2004, 1, 5), date(2004, 2, 1))
        self.assertEqual(set(prompt), {"month", "period_days", "inflow_per_day_last_4_weeks",
                                      "rain_mm_last_4_weeks", "release_per_day_last_4_weeks"})
        self.assertEqual(prompt["release_per_day_last_4_weeks"], [221.314, 207.633, 172.463, 144.144])
        self.assertEqual(prompt["inflow_per_day_last_4_weeks"], [89.07, 79.91, 110.794, 115.687])
        self.assertEqual(prompt["rain_mm_last_4_weeks"], [2, 6, 51, 23])
        raw = people.text("guess_people_v1").lower() + json.dumps(prompt)
        for word in ("2004", "02-02", "reservoir name", "shimen", "shihmen", "taiwan",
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
                self.assertEqual(rows[1]["status"], "failed")
                self.assertIsNone(rows[1]["amount"])
                self.assertEqual(ledger.calls("r1"), 14)
                self.assertFalse(ledger.open())
            execute(self.inputs, ledger, folder, verbose=False)
            self.assertEqual(len(ledger.open()), 4)
            self.assertNotIn(q["key"], [r["key"] for r in ledger.open()])
            self.assertEqual(ledger.calls("r1"), 14)

    def test_reserve_first_then_mask_and_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = api.Ledger(tmp)
            for i in range(26):
                ledger.write(dict(id=str(i), key=f"{i:064x}", part="r1", at=api.now().isoformat(),
                                  status="failed", neurons=1))
            self.assertEqual([r["status"] for r in previous_operator_guesses(self.inputs, ledger)],
                             ["unavailable", "budget", "unavailable"])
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
            self.assertEqual(batches[:2], [1, 4])
            self.assertEqual(len({r["key"] for r in ledger.rows()}), ledger.calls("r1"))
            self.assertLessEqual(ledger.calls("r1"), 60)
            self.assertLessEqual(ledger.neurons_today(), 5000)
            previous = result["people/2021-05-25.json"]["earlier_weeks"]
            self.assertEqual([v["status"] for v in previous], ["unavailable", "ok", "unavailable"])
            self.assertTrue(previous[1]["receipt"]["test_only"])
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
