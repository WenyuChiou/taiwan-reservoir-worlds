"""Detached model and queue tests. Never contact a provider."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline.llm.book import Book
from pipeline.llm.example import example_answer, fake_round
from pipeline.llm.inputs import WEEK, example_inputs
from pipeline.llm.rounds import api, prompt, run_round


class DecisionFormat(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.inputs = example_inputs()
        self.book = Book(self.folder / "records.db")
        self.addCleanup(self.book.close)
        self.ledger = api.Ledger(self.folder / "questions")
        self.state, self.levels = self.inputs.snapshot(WEEK, 7, self.inputs.openings[WEEK])
        network = patch("socket.socket.connect", side_effect=AssertionError("offline"))
        network.start()
        self.addCleanup(network.stop)

    def request(self, arm):
        return prompt.body(prompt.messages(self.state, arm, self.levels), api.BUDGET)

    def test_only_flat_fields_on_wire_nested_after_reading(self):
        body = self.request("none")
        spec = body["response_format"]["json_schema"]
        self.assertIn("one compact single-line JSON", body["messages"][0]["content"])
        self.assertEqual(spec["name"], "decision_v3")
        expected = {"less_release_per_day", "less_downside_zh", "full_downside_zh",
                    "own_release_per_day", "own_downside_zh", "chosen", "reason_zh",
                    "not_known_zh", "would_change_zh", "inputs_used"}
        self.assertEqual(set(spec["schema"]["properties"]), expected)
        self.assertEqual(set(spec["schema"]["required"]), expected)
        obj = example_answer(body)
        for arm in ("less", "full", "own"):
            wire = json.dumps({**obj, "chosen": arm})
            answer, release, issue = prompt.read_answer(wire, self.state)
            self.assertIsNone(issue)
            self.assertEqual(answer["full"], {"downside_zh": obj["full_downside_zh"]})
            self.assertEqual(release, obj.get(arm + "_release_per_day", prompt.demand(self.state)))
            for key in ("less", "own"):
                self.assertEqual(answer[key]["release_per_day"], obj[key + "_release_per_day"])
                self.assertEqual(answer[key]["downside_zh"], obj[key + "_downside_zh"])
            self.assertIsNone(api.answer_only(json.dumps(answer), body))
            self.assertIsNone(prompt.read_answer(json.dumps(answer), self.state)[0])
            self.assertEqual(prompt.read_record(answer, self.state), (answer, release, None))
        for invalid in ({**obj, "other": 1}, {**obj, "less_release_per_day": True},
                        {k: v for k, v in obj.items() if k != "full_downside_zh"}):
            self.assertIsNone(prompt.read_answer(json.dumps(invalid), self.state)[0])

    def pending(self):
        with self.assertRaises(api.Waiting):
            run_round(self.inputs, self.ledger, self.book)
        return self.ledger.open()

    def first(self):
        self.assertEqual(len(self.pending()), 13)
        self.assertEqual(fake_round(self.ledger), 13)
        first, = self.pending()
        self.assertEqual(first["body"], self.request("none"))
        return first

    def close(self, q, finish="stop", value=None, neurons=40):
        api.claim(q["key"], self.ledger)
        if value is None:
            value = example_answer(q["body"])
        data = dict(model=api.BUDGET["model"], usage={"neurons": neurons},
                    choices=[dict(finish_reason=finish, message=dict(content=json.dumps(value)))])
        api.record(q["key"], data, self.ledger)

    def test_only_one_before_first_complete_then_two_more_and_memory(self):
        first = self.first()
        self.assertEqual(self.pending(), [first])
        self.close(first)
        others = self.pending()
        self.assertEqual(len(others), 3)
        self.assertTrue({api.digest(self.request(arm)) for arm in ("must", "reference")}
                        < {q["key"] for q in others})
        self.assertEqual(self.ledger.calls("r1"), 14)
        for q in others:
            if q["key"] != api.digest(self.request("must")):
                self.close(q)
        self.assertEqual([q["body"] for q in self.pending()], [self.request("must")])

    def check_failed_trial(self, **kw):
        self.close(self.first(), **kw)
        with self.assertRaisesRegex(api.Stop, "first flat decision"):
            run_round(self.inputs, self.ledger, self.book)
        self.assertEqual(self.ledger.open(), [])
        self.assertEqual(self.ledger.calls("r1"), 14)

    def test_incomplete_first_stops_without_a_repair(self):
        self.check_failed_trial(finish="length")

    def test_invalid_first_stops_without_a_repair(self):
        self.check_failed_trial(value={})

    def test_unverified_first_stops(self):
        self.check_failed_trial(neurons=None)

    def test_whitespace_only_field_does_not_open_rest(self):
        self.check_failed_trial(value={**example_answer(self.request("none")), "full_downside_zh": "  "})

    def test_two_flat_lengths_stop_even_an_already_queued_claim_after_restart(self):
        for i in range(2):
            self.ledger.write(dict(id=str(i), key=api.digest(i), part="r1", finish="length",
                                   status="failed", neurons=3, at=api.now().isoformat()))
        requests = []
        for arm in ("none", "reference", "must"):
            body = self.request(arm)
            with self.assertRaises(api.Waiting):
                api.ask(body, "r1", self.ledger, send=api.outbox)
            requests.append({"body": body, "key": api.digest(body)})
        self.close(requests[0], finish="length")
        with self.assertRaisesRegex(api.Stop, "two truncated"):
            self.close(requests[1], finish="length")
        self.assertEqual(self.ledger.rows()[-1]["finish"], "length")
        fresh = api.Ledger(self.ledger.dir)
        with self.assertRaisesRegex(api.Stop, "two truncated"):
            api.claim(requests[2]["key"], fresh)
        with self.assertRaisesRegex(api.Stop, "two truncated"):
            run_round(self.inputs, fresh, self.book)
        self.assertEqual(fresh.calls("r1"), 4)
        self.assertEqual(len(fresh.open()), 1)
