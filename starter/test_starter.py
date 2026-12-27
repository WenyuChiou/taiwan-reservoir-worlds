"""python -m unittest discover -s starter     No network, no key, no cost."""
import json, os, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ask_ai, drought, people, prompt
ROOT = ask_ai.ROOT
T = json.loads((ROOT / "starter/test_states.json").read_text(encoding="utf-8"))
REAL = json.loads((ROOT / "fixtures/ai_test_answers.json").read_text(encoding="utf-8"))
DRY = T["dry_week"]
NEED = {"public": 125, "farm": 110}


def reply(chosen="full", less=150, own=180, n=57.0, **over):
    a = {"less_release_per_day": less, "less_downside_zh": "少", "full_downside_zh": "多",
         "own_release_per_day": own, "own_downside_zh": "中", "chosen": chosen,
         "reason_zh": "測試", "not_known_zh": "測試", "would_change_zh": "測試", "inputs_used": ["storage_now", "storage_now"]}
    return 200, {"model": ask_ai.BUDGET["model"], "usage": {"neurons": n}, "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(a), "reasoning": "SECRET THOUGHT"}}], **over}


class Fake:
    def __init__(self, *answers): self.answers, self.n = list(answers), 0
    def __call__(self, body):
        self.n += 1
        a = self.answers[min(self.n, len(self.answers)) - 1]
        return a(body) if callable(a) else a


class Starter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.led = ask_ai.Ledger(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def kw(self, f): return {"send": f, "sleep": lambda s: None}
    def q(self, arm="must", **s): return prompt.body(prompt.messages({**DRY["state"], **s}, arm, DRY["rule"]), ask_ai.BUDGET)

    def test_same_question_is_asked_once(self):
        f = Fake(reply())
        for _ in range(3): ask_ai.ask(self.q(), "r1", self.led, **self.kw(f))
        self.assertEqual((f.n, self.led.calls("r1")), (1, 1))

    def test_calls_cap(self):
        f = Fake(reply(n=1))
        with self.assertRaises(ask_ai.OverBudget):
            for i in range(100): ask_ai.ask(self.q(storage_now=2000 + i), "r1", self.led, **self.kw(f))
        self.assertEqual(f.n, ask_ai.BUDGET["calls_max"]["r1"])

    def test_daily_stop_holds_in_the_worst_case(self):
        f = Fake(reply(n=200))
        with self.assertRaises(ask_ai.DailyStop):
            for i in range(100): ask_ai.ask(self.q(storage_now=2000 + i), "r1", self.led, **self.kw(f))
        self.assertLessEqual(self.led.neurons_today(), ask_ai.BUDGET["stop_at_neurons_per_day"])

    def test_used_up_allocation_stops_at_once(self):
        f = Fake((429, {"error_codes": [3036]}))
        with self.assertRaises(ask_ai.DailyStop): ask_ai.ask(self.q(), "r1", self.led, **self.kw(f))
        self.assertEqual(f.n, 1)

    def test_bad_key_is_not_retried_and_busy_is_tried_twice(self):
        f = Fake((401, {"error_codes": [10000]}))
        with self.assertRaises(ask_ai.Stop): ask_ai.ask(self.q(), "r1", self.led, **self.kw(f))
        self.assertEqual(f.n, 1)
        f = Fake((429, {"error_codes": [3040]}), reply())
        ask_ai.ask(self.q(), "r1", self.led, **self.kw(f)); self.assertEqual(f.n, 2)

    def test_other_model_is_refused(self):
        with self.assertRaises(ask_ai.Stop): ask_ai.ask({**self.q(), "model": "x"}, "r1", self.led, **self.kw(Fake(reply())))

    def test_no_key_and_no_reasoning_on_disk(self):
        os.environ.update(CLOUDFLARE_API_TOKEN="tok-for-test", CLOUDFLARE_ACCOUNT_ID="acc-for-test")
        ask_ai.ask(self.q(), "r1", self.led, **self.kw(Fake(reply())))
        text = "".join(p.read_text(encoding="utf-8") for p in pathlib.Path(self.tmp.name).rglob("*") if p.is_file())
        for bad in ("tok-for-test", "acc-for-test", "SECRET THOUGHT"): self.assertNotIn(bad, text)

    def test_the_arm_none_gets_no_hint(self):
        text = json.dumps(self.q("none"), ensure_ascii=False).lower()
        for w in ("rule", "level", "severe", "share", "must follow", "limit", "規"): self.assertNotIn(w, text)
        self.assertEqual(prompt.messages(DRY["state"], "must", DRY["rule"]), prompt.messages(DRY["state"], "gate", DRY["rule"]))

    def test_real_answers_can_be_read(self):
        want = {"none": 235, "reference": 30, "must": 180, "gate_sent_back": 235}
        for arm, r in want.items(): self.assertEqual(prompt.read_record(REAL[arm]["answer"], DRY["state"])[1:], (r, None))

    def test_gate_uses_code_when_the_model_insists(self):
        f = Fake(reply("full"))
        d = drought.decide(DRY["state"], "gate", DRY["rule"], "r1", self.led, **self.kw(f))
        self.assertEqual((d["release"], d["by"], len(d["sent_back"]), d["overruled"]["release"], f.n), (180, "code_after_rejection", 1, 235, 2))
        d = drought.decide(DRY["state"], "must", DRY["rule"], "r1", self.led, **self.kw(f))
        self.assertEqual((d["release"], d["by"], d["broke_rule"], f.n), (235, "model", True, 2))     # reused, no new call

    def play(self, f):
        # made-up drought: little water until day 270, then rain
        inflow = [max(20, 160 - d * .7) for d in range(270)] + [900] * 38
        rule = lambda day: {"upper": 22000, "lower": 17000, "severe": 8000}
        return drought.run_all(19000, [170] * 28, inflow, [3] * 336, rule, lambda d: NEED, 24600, self.led, **self.kw(f))

    def gate_is_never_above(self, line):
        self.assertTrue(all(d["limit"] is None or d["release"] <= d["limit"] * 1.02 for d in line))

    def test_obedient_model_needs_30_calls(self):
        def good(body):
            return reply("own", own=180) if "binding" in body["messages"][1]["content"] else reply("full")
        f = Fake(good); r = self.play(f)
        self.assertEqual([len(x) for x in r.values()], [10] * 4)
        self.assertEqual(f.n, 30); self.assertEqual(r["must"], r["gate"])
        self.assertTrue(all(d["by"] == "model" for x in r.values() for d in x))       # an empty reservoir is no failure
        self.assertGreater(sum(d["days_without_enough_water"] for d in r["none"]), 0)

    def test_stubborn_model_stays_inside_the_cap_and_every_line_is_complete(self):
        f = Fake(reply("full")); r = self.play(f)
        self.assertLessEqual(self.led.calls("r1"), ask_ai.BUDGET["calls_max"]["r1"])
        self.assertEqual([len(x) for x in r.values()], [10] * 4); self.gate_is_never_above(r["gate"])

    def test_broken_answers_never_lift_the_gate(self):
        n = [0]
        def odd(body):
            n[0] += 1
            return reply("full") if n[0] % 3 else (200, {"model": ask_ai.BUDGET["model"], "usage": {"neurons": 40}, "choices": [{"finish_reason": "stop", "message": {"content": "{"}}]})
        r = self.play(Fake(odd)); self.gate_is_never_above(r["gate"]); self.assertEqual(len(r["gate"]), 10)

    def test_a_stopped_run_goes_on_without_asking_again(self):
        def good(body): return reply("own", own=180)
        whole = self.play(Fake(good)); asked = self.led.calls("r1")
        self.tearDown(); self.setUp()
        with self.assertRaises(ask_ai.Stop): self.play(Fake(*[good] * 20, (503, {})))
        g = Fake(good); self.assertEqual(self.play(g), whole); self.assertEqual(g.n, asked - 20)

    def test_the_daily_stop_locks_nothing(self):
        with self.assertRaises(ask_ai.DailyStop): self.play(Fake(reply("own", own=180, n=400)))

    def test_another_model_is_not_used(self):
        with self.assertRaises(ask_ai.Stop): ask_ai.ask(self.q(), "r1", self.led, **self.kw(Fake(reply(model="other"))))
        self.assertFalse((self.led.dir / "answers").exists())

    def test_the_monthly_cap_starts_again_and_a_missing_key_costs_nothing(self):
        self.led.write({"id": "old", "part": "r2_per_month", "at": "2020-01-01T00:00:00+00:00", "status": "ok", "neurons": 1})
        self.assertEqual(self.led.calls("r2_per_month"), 0)
        for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"): os.environ.pop(k, None)
        with self.assertRaises(ask_ai.Stop): ask_ai.ask(self.q(), "r1", self.led)
        self.assertEqual(self.led.calls("r1"), 0)

    def test_the_ledger_is_pushed_after_every_call_and_a_failed_push_stops(self):
        from unittest.mock import patch
        (self.led.dir / ".git").mkdir()
        helper = self.led.dir / "safe_push.py"
        helper.touch()
        with patch.dict(os.environ, {"AI_LEDGER_SYNC": str(helper)}), patch.object(
                ask_ai.subprocess, "run") as publish:
            publish.return_value.returncode = 0
            publish.return_value.stdout = b'{"version":1,"retired":[]}'
            with self.assertRaises(ask_ai.Waiting):
                ask_ai.ask(self.q(), "r1", self.led, send=ask_ai.outbox)
            key = ask_ai.digest(self.q())
            ask_ai.claim(key, self.led)
            self.assertEqual(publish.call_count, 2)
            ask_ai.record(key, reply()[1], self.led)
            self.assertEqual(publish.call_count, 3)
            self.assertEqual(publish.call_args.args[0][1:], [str(helper), "ledger", "--save"])
            publish.return_value.returncode = 1
            with self.assertRaises(ask_ai.Waiting):
                ask_ai.ask(self.q(storage_now=1), "r1", self.led, send=ask_ai.outbox)
            key = ask_ai.digest(self.q(storage_now=1))
            with self.assertRaises(ask_ai.Stop):
                ask_ai.claim(key, self.led)
            self.assertEqual(self.led.calls("r1"), 2)
            publish.return_value.returncode = 0
            with self.assertRaises(ask_ai.Stop):
                ask_ai.claim(key, self.led)

    def test_people_part_is_13_questions_asked_once(self):
        def one(body):
            f = body["response_format"]["json_schema"]["schema"]["required"]
            return 200, {"model": ask_ai.BUDGET["model"], "usage": {"neurons": 31}, "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({k: 100 if "per_day" in k else "測試" for k in f})}}]}
        f = Fake(one)
        for _ in range(2): r = people.run(DRY["state"], 400, self.led, **self.kw(f))
        self.assertEqual((f.n, len(r), sum(k.startswith("you") for k in r)), (9 + len(people.minds()), 9 + len(people.minds()), 8)); self.assertTrue(all(r.values()))

    def test_no_question_about_people_mentions_a_rule_or_the_coming_week(self):
        for body in people.questions(DRY["state"], 400).values():
            t = json.dumps(body, ensure_ascii=False).lower()
            for w in ("severe", "must follow", "規線", "石門", "shihmen", "2021"): self.assertNotIn(w, t)

    def test_minds_name_a_source_and_never_an_answer(self):
        ms = {m["id"]: m for m in people.minds()}
        self.assertLessEqual({"plain", "loss", "habit", "threat"}, set(ms))
        for bad in ("You release 100 a day.", "You want to save water.", "You cut early."): self.assertTrue(people.check_mind({**ms["loss"], "prompt": bad}, "loss"))
        self.assertTrue(people.check_mind({**ms["loss"], "sources": []}, "loss"))


    def test_the_road_without_a_key_gives_the_same_result(self):
        def good(body):
            if ask_ai.DECISION_FORMAT == body["response_format"]["json_schema"]["name"]: return reply("own", own=180)
            f = body["response_format"]["json_schema"]["schema"]["required"]
            return 200, {"model": ask_ai.BUDGET["model"], "usage": {"neurons": 31}, "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({k: 100 if "per_day" in k else "測試" for k in f})}}]}
        want = self.play(Fake(good)), people.run(DRY["state"], 400, self.led, **self.kw(Fake(good)))
        n = self.led.calls("r1"); self.tearDown(); self.setUp(); rounds = 0
        while True:
            try: people.run(DRY["state"], 400, self.led, **self.kw(ask_ai.outbox)); got = self.play(ask_ai.outbox); break
            except ask_ai.Waiting: rounds += 1
            self.assertLess(rounds, 14)
            for f in list((self.led.dir / "outbox").glob("*.json")):
                q = json.loads(f.read_text(encoding="utf-8")); ask_ai.record(q["key"], good(q["body"])[1], self.led)
        self.assertEqual((got, people.run(DRY["state"], 400, self.led, **self.kw(ask_ai.outbox))), want)
        self.assertEqual(self.led.calls("r1"), n)


    def test_outbox_never_holds_more_than_may_be_asked_and_loses_no_answer(self):
        for i in range(ask_ai.BUDGET["calls_max"]["r1"] - 1): self.led.write({"id": f"x{i}", "part": "r1", "at": ask_ai.now().isoformat(), "status": "ok", "neurons": 1})
        with self.assertRaises(ask_ai.Waiting): people.run(DRY["state"], 400, self.led, **self.kw(ask_ai.outbox))
        files = list((self.led.dir / "outbox").glob("*.json")); self.assertEqual(len(files), 1)
        with self.assertRaises(ask_ai.Stop): ask_ai.record(files[0].stem, {"errors": [{"code": 3036}]}, self.led)
        self.assertTrue(files[0].exists()); self.assertEqual(self.led.calls("r1"), 59)
        ask_ai.record(files[0].stem, {"model": ask_ai.BUDGET["model"], "usage": {"neurons": 9}, "choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}, self.led)
        self.assertFalse(files[0].exists()); self.assertEqual(self.led.calls("r1"), 60)
        self.assertEqual({json.loads(f.read_text(encoding="utf-8"))["source"] for f in (self.led.dir / "answers").glob("*.json")}, {"outbox"})

    def test_made_up_answers_cannot_enter_the_real_ledger(self):
        (self.led.dir / ".git").mkdir()
        with self.assertRaises(ask_ai.Stop): people.run(DRY["state"], 400, self.led, **self.kw(Fake(lambda b: (200, {}))))

    def test_people_part_runs_without_the_operators_record(self):
        s = {k: v for k, v in DRY["state"].items() if k != "release_per_day_last_4_weeks"}
        self.assertEqual(len(people.questions(s, 400)), 9 + len(people.minds()))


if __name__ == "__main__":
    unittest.main()
