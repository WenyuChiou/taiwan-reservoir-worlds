"""No old outbox entry is ever dispatchable, even after changing inputs."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline.llm.example import fake_round
from pipeline.llm.inputs import measured_inputs
from pipeline.llm.rounds import api
from scripts.ai_round import execute


def prior(i):
    body = dict(model=api.BUDGET["model"], max_tokens=1000, reasoning_effort="low",
                messages=[{"role": "user", "content": "withdrawn offline example " + str(i)}])
    return {"body": body, "part": "r1", "key": api.digest(body)}


class CalendarPlan(unittest.TestCase):
    def test_plan_counts_only_selected_weeks_and_separates_attempts_from_neurons(self):
        from pipeline.llm.rounds import drought
        with patch("socket.socket.connect", side_effect=AssertionError("offline")):
            plan = drought.plan_text()
        self.assertIn("Operator weeks: 2 of 2 (2015-03-23, 2021-05-25)", plan)
        self.assertIn("Skipped for insufficient evidence: none", plan)
        self.assertIn("Base questions: 48.", plan)
        self.assertIn("18 already used + 3 new weekly + 30 drought = 51", plan)
        self.assertIn("9 remaining", plan)
        self.assertIn("Maximum attempts: 60.", plan)
        self.assertIn("Daily stop: 5000 neurons (UTC).", plan)
        self.assertNotIn("at most 3420", plan)
        weeks = [{"year": 2015, "date": None}, {"year": 2021, "date": "2021-05-25"}]
        with patch("pipeline.simulate.published.calendar_data", return_value=(None, None, {"weeks": weeks})):
            self.assertIn("Base questions: 47.", drought.plan_text())


class Reserved(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.ledger = api.Ledger(self.work / "batch")
        self.outbox = self.ledger.dir / "outbox"
        self.old = [prior(i) for i in range(13)]
        self.keys = frozenset(q["key"] for q in self.old)
        for q in self.old:
            api.put_new(self.outbox / (q["key"] + ".json"), q)

    def manifest(self):
        return {p.name: p.read_bytes() for p in self.outbox.glob("*.json")}

    def test_shared_input_lock_required_before_the_first_open_question(self):
        from dataclasses import replace
        (self.ledger.dir / ".git").mkdir()
        before = self.manifest()
        with patch.object(self.ledger, "retired", return_value=self.keys, create=True):
            with self.assertRaisesRegex(api.Stop, "input fingerprint"):
                execute(replace(measured_inputs(), sample=False), self.ledger, self.work, verbose=False)
        self.assertEqual(self.manifest(), before)
        self.assertFalse((self.work / "input.sha256").exists())

    def test_unchanged_undispatchable_and_free_of_charges(self):
        before = self.manifest()
        with patch.object(self.ledger, "retired", return_value=self.keys, create=True):
            self.assertEqual(len(self.ledger.open()), 0)
            item = self.old[0]
            for action in (lambda: api.ask(item["body"], "r1", self.ledger, send=api.outbox),
                           lambda: api.claim(item["key"], self.ledger),
                           lambda: api.record(item["key"], {}, self.ledger, status=429)):
                with self.assertRaisesRegex(api.Stop, "retired"):
                    action()
            self.assertEqual(self.ledger.calls("r1"), 0)
            self.assertEqual(self.ledger.neurons_today(), 0)
            self.assertEqual(self.ledger.remaining("r1"), 60)
            self.assertEqual(self.ledger.remaining("r3"), 20)
            self.assertEqual(self.manifest(), before)

    def test_read_only_policy_and_loss_of_an_archived_entry(self):
        (self.ledger.dir / ".git").mkdir()
        helper = self.work / "safe_push.py"
        helper.touch()
        with patch.dict(api.os.environ, {"AI_LEDGER_SYNC": str(helper)}), patch.object(
                api.subprocess, "run") as query:
            query.return_value.returncode = 0
            query.return_value.stdout = json.dumps({"version": 1, "retired": sorted(self.keys)}).encode()
            self.assertEqual(self.ledger.open(), [])
            self.assertEqual(query.call_args.args[0][1:], [str(helper), "ledger", "--retired"])
            self.assertEqual(query.call_count, 1)
            other = api.Ledger(self.ledger.dir)
            next(self.outbox.glob("*.json")).unlink()
            with self.assertRaises(api.Stop):
                self.ledger.open()
            with self.assertRaises(api.Stop):
                other.open()
            for raw in (b"{}", b"broken", b'{"version":2,"retired":[]}',
                        b'{"version":1,"retired":["malformed"]}'):
                query.return_value.stdout = raw
                with self.assertRaises(api.Stop):
                    api.Ledger(self.ledger.dir).open()

    def test_sending_one_of_the_archived_questions_is_always_a_hard_stop(self):
        with patch.object(self.ledger, "retired", return_value=self.keys):
            self.ledger.write(dict(id="a", key=self.old[0]["key"], part="r1",
                                   at=api.now().isoformat(), neurons=1, status="failed"))
            with self.assertRaisesRegex(api.Stop, "retired"):
                self.ledger.remaining("r1")

    def test_pending_and_failed_attempts_share_the_same_ceiling(self):
        before = self.manifest()
        with patch.object(self.ledger, "retired", return_value=self.keys):
            for i in range(59):
                self.ledger.write(dict(id=str(i), key=api.digest({"done": i}), part="r1",
                                       at=api.now().isoformat(), neurons=1, status="failed"))
            q = prior(999)
            with self.assertRaises(api.Waiting):
                api.ask(q["body"], "r1", self.ledger, send=api.outbox)
            self.assertEqual(self.ledger.open(), [q])
            with self.assertRaises(api.Waiting):
                api.ask(prior(1000)["body"], "r1", self.ledger, send=api.outbox)
            self.assertEqual(self.ledger.open(), [q])
            api.claim(q["key"], self.ledger)
            self.assertEqual(self.ledger.remaining("r1"), 0)
            api.record(q["key"], {}, self.ledger, status=408)
            self.assertEqual(self.ledger.calls("r1"), 60)
            with self.assertRaises(api.OverBudget):
                api.ask(prior(1001)["body"], "r1", self.ledger, send=api.outbox)
            self.assertEqual(before, self.manifest())

    def test_detached_rehearsal_reserves_core_and_replays_without_resend(self):
        before = self.manifest()
        with patch("socket.socket.connect", side_effect=AssertionError("no network")), \
                patch.object(self.ledger, "retired", return_value=self.keys, create=True):
            inputs = measured_inputs()
            result, sizes = execute(inputs, self.ledger, self.work, fixture=fake_round, verbose=False)
            self.assertEqual(sizes[:4], [13, 1, 1, 3])
            weeks = result["people/2021-05-25.json"]["earlier_weeks"]
            self.assertEqual([w["status"] for w in weeks], ["ok"])
            self.assertEqual(weeks[-1]["date"], "2015-03-23")
            self.assertGreaterEqual(self.ledger.calls("r1"), 48)
            self.assertLessEqual(self.ledger.calls("r1"), 60)
            self.assertLessEqual(self.ledger.neurons_today(), 5000)
            self.assertEqual(self.ledger.remaining("r1"), 60 - self.ledger.calls("r1"))
            self.assertEqual(self.manifest(), before)
            self.assertFalse(set(row["key"] for row in self.ledger.rows()) & self.keys)
            self.assertTrue(all(row["test_only"] for row in self.ledger.rows()))
            arms = result["policy/drought_2020_21.json"]["arms"]
            self.assertTrue(all(len(arm["days"]) == 308 for arm in arms.values()))
            self.assertTrue(all(r["rule_check"]["ok"] for r in arms["gate"]["records"]))
            replay = execute(inputs, self.ledger, self.work, fixture=lambda _: self.fail("again"), verbose=False)
            self.assertEqual(replay, (result, []))
