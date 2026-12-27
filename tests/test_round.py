"""Offline end-to-end invariants. No provider or network access."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from pipeline.llm.inputs import START, WEEK, ONE, END, example_inputs, scale_check, audited_inputs
from pipeline.llm.rounds import CHOOSE, DRY, ARMS, api, drought, people, prompt, run_round, pilot
from pipeline.llm.book import Book, check_scope, verify
from pipeline.llm.example import example_answer, fake_round
from pipeline.llm.checks import evaluate
from pipeline.llm.site import review, scan_text, PATHS
from pipeline.simulate.rules import CURVES, MissingSource
from scripts.ai_round import execute


class FirstRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder = Path(cls.tmp.name)
        cls.inputs = example_inputs()
        cls.ledger = api.Ledger(cls.folder / "example")
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            cls.files, cls.batches = execute(cls.inputs, cls.ledger, cls.folder,
                                             fixture=fake_round, verbose=False)
        cls.week = cls.files["choose/2021-05-25.json"]
        cls.policy = cls.files["policy/drought_2020_21.json"]
        cls.people = cls.files["people/2021-05-25.json"]

    def test_04_13_20_24_28_29_40_inputs_are_blind_and_scaled(self):
        previous = [self.inputs.observations[WEEK - i * ONE] for i in range(1, 29)]
        plan = sum(o.inflow for o in previous[:7]) / 7
        for n in (.59, .9, 1, 1.1, 1.61, 0, -1, float("nan")):
            with self.assertRaises(ValueError):
                scale_check(n)
        scale = self.inputs.scale
        state, rule = self.inputs.snapshot(WEEK, 7, 2053)
        self.assertAlmostEqual(state["inflow_per_day_last_4_weeks"][-1], plan * scale, places=3)
        self.assertAlmostEqual(state["capacity"], self.inputs.capacity[2021] * scale)
        self.assertAlmostEqual(state["storage_now"], 2053 * scale)
        self.assertEqual(state["month"], "late May")
        now = self.inputs.observations[WEEK]
        modified = dict(self.inputs.observations)
        modified[WEEK] = replace(now, rain_mm=999999, inflow=999999, candidate_release=888888)
        modified[WEEK - ONE] = replace(previous[0], candidate_release=777777)
        unseen = replace(self.inputs, observations=modified, operators={
            WEEK - i * ONE: {"release": 1234567, "storage": 456789} for i in range(1, 29)})
        self.assertEqual(unseen.snapshot(WEEK, 7, 2053), (state, rule))
        with_people = unseen.snapshot(WEEK, 7, 2053, people=True)[0]
        self.assertIn("release_per_day_last_4_weeks", with_people)
        self.assertNotIn("release_per_day_last_4_weeks", state)
        requests = {arm: prompt.body(prompt.messages(state, arm, rule), api.BUDGET) for arm in ARMS}
        self.assertEqual(requests["gate"], requests["must"])
        for q in list(requests.values()) + list(people.questions(state, 400 * scale).values()):
            raw = json.dumps(q, ensure_ascii=False).lower()
            for banned in ("石門", "shimen", "shihmen", "taoyuan", "桃園", "taiwan", "台灣", "烏山頭",
                           "2020", "2021", "05-25", "1234567", "777777", "999999"):
                self.assertNotIn(banned, raw)
            self.assertNotRegex(raw, r"(?<![\d.])(?:2053|20526)(?![\d.])")
        for q in [requests["none"], *people.questions(state, 400 * scale).values()]:
            raw = json.dumps(q, ensure_ascii=False).lower()
            for banned in ("rule", "curve", "lower", "severe", "規線", "折扣", "discount"):
                self.assertNotIn(banned, raw)

    def test_06_10_16_snapshot_to_saved_site(self):
        self.assertEqual(self.batches[0], 13)
        self.assertEqual(len(self.people["items"]), 13)
        self.assertEqual(self.people["valid"], 13)
        self.assertEqual(set(self.files), set(PATHS))
        self.assertEqual(self.ledger.calls("r1"), sum(self.batches))
        self.assertLessEqual(sum(self.batches), 60)
        self.assertLessEqual(self.ledger.neurons_today(), 5000)
        for arm, line in self.policy["arms"].items():
            self.assertEqual(len(line["records"]), 10)
            self.assertEqual(len(line["days"]), 308)
            self.assertEqual(line["days"][-1]["date"], END.isoformat())
            verify(line["records"])
            for r in line["records"]:
                self.assertLess(r["input"]["as_of"], r["period"]["from"])
                self.assertEqual(r["model"]["provider"], "mock")
                self.assertTrue(r["sample"])
                self.assertEqual(r["period"]["days"], next(n for d,n in drought.starts()
                                                            if d.isoformat() == r["period"]["from"]))
                self.assertEqual(r["steps"][-1]["step"], "locked")
                self.assertNotIn("human", r)
                self.assertNotIn("operator", r)
            for d in line["days"]:
                self.assertAlmostEqual(d["start"] + d["inflow"] + d["adjustment"] + d["underflow"],
                                       d["end"] + d["applied"] + d["spill"])
            self.assertEqual(line["stats"]["days"], 308)
        self.assertIsNone(self.week["comparison"])
        self.assertEqual(self.week["rain"][5], 95)
        self.assertEqual(self.week["rain"][0], 3)
        db = self.folder / "decisions.sqlite"
        with sqlite3.connect(db) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(connection.execute("SELECT count(*) FROM decision WHERE track='policy'").fetchone()[0], 44)
        connection.close()
        for path in [db, *(self.folder / "site").rglob("*.json")]:
            data = path.read_bytes()
            for marker in (b'"reasoning":', b'"reasoning_content":', b"private-draft", b"SECRET THOUGHT"):
                self.assertNotIn(marker, data)

    def test_06_27_restart_and_tamper_detection(self):
        n = self.ledger.calls("r1")
        for _ in range(2):
            out, batches = execute(self.inputs, self.ledger, self.folder,
                                   fixture=lambda _: self.fail("reissued"), verbose=False)
            self.assertEqual(out, self.files)
            self.assertEqual(batches, [])
        self.assertEqual(self.ledger.calls("r1"), n)
        changed = deepcopy(self.policy["arms"]["none"]["records"])
        changed[1]["release_per_day"] = -1
        with self.assertRaisesRegex(ValueError, "chain"):
            verify(changed)

    def test_08_31_38_reject_even_one_bad_record(self):
        for word in ("gh" + "p_" + "Q" * 23, "翡" + "翠", "f" + "hy.wra.gov.tw", "api." + "cloudflare.com"):
            with self.assertRaises(ValueError):
                scan_text(word, "bad")
        with self.assertRaisesRegex(ValueError, "index.json"):
            review(self.files, production=True)
        minimal = {k: dict(track=t, label_zh="示意", sources=[], rebuilt=[], sample=False,
                           rule_verified=True) for k,t in PATHS.items()}
        minimal["index.json"]["model"] = api.BUDGET["model"]
        with patch.dict(CURVES, verified=True):
            for field, value in (("sample", True), ("source", "mock"), ("test_only", True),
                                 ("verified", False), ("provider", "mock"), ("model", "missing")):
                bad = deepcopy(minimal)
                bad["policy/drought_2020_21.json"]["nested"] = [{field: value}]
                with self.assertRaisesRegex(ValueError, "policy/drought_2020_21.json"):
                    review(bad, production=True)
            for model in ({"enabled": True}, {"enabled": True, "public_ok": False}):
                with self.assertRaisesRegex(ValueError, "index.json"):
                    review(minimal, production=True, models=[dict(model, model=api.BUDGET["model"])])

    def test_15_29_rejection_checks_explanations_and_limit(self):
        state, levels = self.inputs.snapshot(WEEK, 7, 2053)
        q = prompt.body(prompt.messages(state, "must", levels), api.BUDGET)
        answer, _, _ = prompt.read_answer(json.dumps(example_answer(q)), state)
        answer["reason_zh"] = "我看到還有 991823。"
        answer["less"]["release_per_day"] = prompt.demand(state)
        answer["own"]["release_per_day"] = state["capacity"] + 1
        answer["not_known_zh"] = "storage_now"
        checks = evaluate(answer, state, levels, WEEK, self.inputs.scale, state)
        for flag in ("numbers_found", "less_is_less", "feasible", "text_ok"):
            self.assertFalse(checks[flag], flag)
        self.assertEqual(checks["unknown_numbers"], [991823])
        self.assertFalse(drought.exceeds(102, 100))
        self.assertTrue(drought.exceeds(102.000001, 100))
        self.assertTrue(any(r["rejected"] for r in self.policy["arms"]["gate"]["records"]))
        for r in self.policy["arms"]["gate"]["records"]:
            self.assertTrue(r["rule_check"]["ok"])
            self.assertLessEqual(len(r["rejected"]), 1)
            for rejection in r["rejected"]:
                self.assertIn("answer", rejection)
                self.assertIn("上限", rejection["reason_zh"])
        for arm in ("none","reference","must"):
            self.assertFalse(any(r["rejected"] for r in self.policy["arms"][arm]["records"]))

    def test_19_five_scopes_and_no_cross_track_averages(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Book(Path(tmp) / "isolated.db")
            try:
                row = self.week["arms"]["must"]["records"][0]
                for i, track in enumerate(("check","policy","history","live","future"), start=1):
                    identity, _, _ = book.snapshot(track, "same", "must", "2021-05-25", {"value": i})
                    record = deepcopy(row)
                    del record["record_sha256"]
                    record.update(track=track, decision_id=identity, release_per_day=i)
                    record["scenario"]["key"] = "same"
                    book.lock(record, [])
                    for scenario in ("wrong_forecast", "farm", "grow"):
                        with self.assertRaises(ValueError):
                            check_scope(track, scenario, {"nested": [{"human_release": 4}]})
                for i, track in enumerate(("check","policy","history","live","future"), start=1):
                    retrieved = book.records(track, "same", "must")
                    self.assertEqual([r["release_per_day"] for r in retrieved], [i])
                    self.assertEqual(book.history(track, "same", "must"), [])
                    self.assertEqual(book.records(track, "other", "must"), [])
            finally:
                book.close()


class Interruptions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.ledger = api.Ledger(self.folder / "offline")
        self.inputs = example_inputs()

    def test_07_missing_late_corrected_and_first_thirteen(self):
        with self.assertRaises(MissingSource):
            audited_inputs(self.folder / "absent.json", self.folder / "scale.json")
        rows = dict(self.inputs.observations)
        del rows[WEEK - ONE]
        with self.assertRaises(MissingSource):
            replace(self.inputs, observations=rows).snapshot(WEEK, 7, 2053)
        book = Book(self.folder / "events.db")
        self.addCleanup(book.close)
        book.snapshot("live", "arrival", "must", "2021-05-25", {"n": 1})
        with self.assertRaisesRegex(ValueError, "corrected_input"):
            book.snapshot("live", "arrival", "must", "2021-05-25", {"n": 2})
        self.assertEqual(book.db.execute("SELECT count(*) FROM events WHERE track='live'").fetchone()[0], 1)
        with self.assertRaises(api.Waiting):
            run_round(self.inputs, self.ledger, book)
        self.assertEqual(len(self.ledger.open()), 13)
        for i, q in enumerate(self.ledger.open()):
            api.claim(q["key"], self.ledger)
            if i < 2:
                api.record(q["key"], {}, self.ledger, status=408)
            elif i < 4:
                api.record(q["key"], {"model": api.BUDGET["model"], "usage": {"neurons": 40},
                           "choices": [{"finish_reason": "refusal", "message": {}}]}, self.ledger)
            else:
                api.record(q["key"], {"model": api.BUDGET["model"], "usage": {"neurons": 40},
                           "choices": [{"finish_reason": "stop",
                                        "message": {"content": json.dumps(example_answer(q["body"]))}}]}, self.ledger)
        self.assertEqual(pilot(self.inputs, self.ledger)["valid"], 9)
        with self.assertRaisesRegex(api.Stop, "ten"):
            run_round(self.inputs, self.ledger, book)
        self.assertEqual(self.ledger.calls("r1"), 13)
        self.assertEqual(self.ledger.open(), [])

    def test_15_broken_format_repaired_once(self):
        state, levels = self.inputs.snapshot(WEEK, 7, 2053)
        def broken(req):
            obj = example_answer(req, broken=True)
            return 200, dict(model=api.BUDGET["model"], usage=dict(neurons=42),
                             choices=[dict(finish_reason="stop", message=dict(content=json.dumps(obj)))])
        out = drought.decide(state, "none", levels, "r1", self.ledger, send=broken, sleep=lambda _: None)
        self.assertEqual(out["by"], "model")
        self.assertEqual(self.ledger.calls("r1"), 2)
        self.assertEqual(self.ledger.rows()[0]["status"], "failed")

    def test_27_39_stubborn_all_four_lines_reach_the_end(self):
        # No format retries, but always pick full even after a gate rejection.
        fixture = lambda ledger: fake_round(ledger, stubborn=True)
        result, first = execute(self.inputs, self.ledger, self.folder, fixture=fixture, stop_after=5,
                                verbose=False)
        self.assertIsNone(result)
        self.assertEqual(first[0], 13)
        before = self.ledger.rows()
        files, rest = execute(self.inputs, self.ledger, self.folder, fixture=fixture, verbose=False)
        rows = self.ledger.rows()
        self.assertEqual(rows[:len(before)], before)
        self.assertEqual(len(rows), sum(first+rest))
        self.assertEqual(len({r["key"] for r in rows}), len(rows))
        self.assertLessEqual(len(rows), 60)
        self.assertLessEqual(self.ledger.neurons_today(), 5000)
        for arm, line in files["policy/drought_2020_21.json"]["arms"].items():
            self.assertEqual(len(line["records"]), 10)
            self.assertEqual(len(line["days"]), 308)
            self.assertEqual(line["days"][-1]["date"], "2021-07-05")
        week = files["choose/2021-05-25.json"]["arms"]
        gate = week["gate"]["records"][0]
        must = week["must"]["records"][0]
        self.assertEqual(gate["requests"][0], must["requests"][0])
        self.assertTrue(gate["model"]["cached"])
        self.assertTrue(gate["rule_check"]["overruled"])
        self.assertEqual(gate["rule_check"]["decided_by"], "code_after_rejection")
        from scripts.replay_checks import validate_line
        pointer = deepcopy(week["gate"])
        check = lambda: validate_line(self.inputs, CHOOSE, "gate", pointer, lambda *a: None)
        check()
        final = pointer["records"][0]
        final["model"]["receipts"][-1]["status"] = "http 503"
        with self.assertRaisesRegex(ValueError, "terminal"):
            check()
        final["model"]["receipts"][-1]["status"] = "ok"
        final["answer"]["chosen"] = "less"
        final["answer"]["less"]["release_per_day"] = 0
        with self.assertRaisesRegex(ValueError, "override"):
            check()
        self.assertFalse(must["rule_check"]["ok"])
        self.assertEqual(len(gate["rejected"]), 1)
        self.assertEqual(must["rejected"], [])

    def test_recall_closes_before_any_drought_prompt(self):
        from pipeline.llm.rounds import memory_question
        book = Book(self.folder / "sequence.sqlite")
        self.addCleanup(book.close)
        with self.assertRaises(api.Waiting):
            run_round(self.inputs, self.ledger, book)
        fake_round(self.ledger)
        with self.assertRaises(api.Waiting):
            run_round(self.inputs, self.ledger, book)
        self.assertEqual(len(self.ledger.open()), 1)
        self.assertNotIn(api.digest(memory_question()), {q["key"] for q in self.ledger.open()})
        fake_round(self.ledger)
        with self.assertRaises(api.Waiting):
            run_round(self.inputs, self.ledger, book)
        self.assertIn(api.digest(memory_question()), {q["key"] for q in self.ledger.open()})
        self.assertEqual(len(self.ledger.open()), 3)
        self.assertEqual(book.db.execute("SELECT count(*) FROM snapshot WHERE track='policy' AND case_key=?",
                                         (DRY,)).fetchone()[0], 0)

    def test_open_week_correction_holds_last_discretionary_slot(self):
        from pipeline.llm.rounds import line
        book = Book(self.folder / "reserve.sqlite")
        self.addCleanup(book.close)
        with self.assertRaises(api.Waiting):
            line(self.inputs, self.ledger, book, CHOOSE, "must")
        fake_round(self.ledger, stubborn=True)
        line(self.inputs, self.ledger, book, CHOOSE, "must")
        for i in range(52):
            self.ledger.write(dict(id=str(i), key=f"{i:064x}", part="r1", at=api.now().isoformat(),
                                   status="failed", neurons=1))
        self.assertEqual(self.ledger.calls("r1"), 53)
        with self.assertRaises(api.Waiting):
            line(self.inputs, self.ledger, book, CHOOSE, "gate", 6)
        pending = self.ledger.open()
        self.assertEqual(len(pending), 1)
        self.assertEqual(len(pending[0]["body"]["messages"]), 4)
        try:
            line(self.inputs, self.ledger, book, DRY, "gate", 6)
        except api.Waiting:
            pass
        self.assertEqual(self.ledger.open(), pending)

    def test_dated_storage_and_capacity_as_of_first_use(self):
        from pipeline.llm.inputs import check_availability
        data = {"start_available_on": "2020-01-02", "capacity_available_on": "2019-12-24",
                "plan_available_on": "2020-05-01", "published_on": "2021-05-01"}
        check_availability(2020, data)
        for field in ("start_available_on", "capacity_available_on", "plan_available_on"):
            with self.assertRaises(MissingSource):
                check_availability(2020, {**data, field: START.isoformat()})
            with self.assertRaises(MissingSource):
                check_availability(2020, {k: v for k, v in data.items() if k != field})
        with self.assertRaises(MissingSource):
            check_availability(2021, {**data, "capacity_available_on": "2021-02-03"})
