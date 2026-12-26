"""Personal trials use only made-up observations, a local responder and a disposable folder."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from pipeline.llm.example import example_answer
from pipeline.llm.rounds import api
from pipeline.providers import trial

DUMMY = "fixture-value"
ACCOUNT = "0" * 32
SETTINGS = f"CLOUDFLARE_ACCOUNT_ID={ACCOUNT}\nCLOUDFLARE_API_TOKEN={DUMMY}\nWORKERS_FREE_ONLY=yes\n"


class LocalReply(io.BytesIO):
    status = 200


class Personal(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ini = self.root / ".env"
        self.ini.write_text(SETTINGS, encoding="utf8")
        self.output = io.StringIO()
        self.requests = []
        self.errors = []
        self.reply = "ok"
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("network")))
        self.enterContext(patch.object(api.os, "environ", {}))
        self.enterContext(patch.object(run, "ROOT", self.root))
        self.enterContext(patch.object(trial, "pause", lambda _: None))
        self.opener = self.enterContext(patch.object(api.urllib.request, "build_opener"))
        self.opener.return_value.open.side_effect = self.respond

    def respond(self, req, timeout):
        self.assertIn(api.NoRedirect, self.opener.call_args.args)
        self.assertEqual(req.full_url, f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/v1/chat/completions")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Authorization"), "Bearer " + DUMMY)
        self.assertEqual(timeout, 120)
        self.assertNotIn(DUMMY.encode(), req.data)
        body = json.loads(req.data)
        self.requests.append(body)
        self.assertEqual(body["model"], "@cf/openai/gpt-oss-120b")
        if self.reply == "timeout":
            raise TimeoutError("test only " + DUMMY)
        if self.reply == "short_error":
            class ShortRead(io.BytesIO):
                def read(self, *args):
                    raise api.http.client.IncompleteRead(b"")

            self.errors.append(api.urllib.error.HTTPError(req.full_url, 503, "", {}, ShortRead()))
            raise self.errors[-1]
        if self.reply == "allocation":
            payload = json.dumps({"errors": [{"code": 3036, "message": DUMMY}]}).encode()
            self.errors.append(api.urllib.error.HTTPError(req.full_url, 429, "", {}, io.BytesIO(payload)))
            raise self.errors[-1]
        if self.reply == "oversized":
            return LocalReply(b"x" * 1_000_001)
        message = dict(content=json.dumps(example_answer(body)), reasoning="discard this reasoning")
        case = self.reply
        if case == "echo":
            answer = example_answer(body)
            answer["reason_zh"] = DUMMY
            message["content"] = json.dumps(answer)
        if case == "format":
            message["content"] = "{}"
        data = dict(model="other" if case == "mismatch" else body["model"],
                    choices=[dict(message=message, finish_reason=case if case in ("refusal", "length") else "stop")])
        if case != "unknown":
            data["usage"] = {"neurons": 41, "prompt_tokens": 700, "completion_tokens": 421}
        return LocalReply(json.dumps(data).encode())

    def execute(self, *options, count=3):
        args = ["run.py", "decide", "--decisions", str(count), *options]
        with patch("sys.argv", args), redirect_stdout(self.output):
            run.main()

    def assert_clean(self):
        saved = "".join(f.read_text("utf-8") for f in self.root.rglob("*") if f.is_file() and f != self.ini)
        for marker in (DUMMY, ACCOUNT, "discard this reasoning", "Bearer "):
            self.assertNotIn(marker, saved + self.output.getvalue())
        self.assertFalse((self.root / "web").exists())

    def test_cli_reads_one_week_three_ways_and_never_sends_twice(self):
        self.execute(count=1)
        self.execute()
        self.execute()
        self.assertEqual(len(self.requests), 3)
        self.assertEqual(len({api.digest(b) for b in self.requests}), 3)
        self.assertNotIn("Operating levels", self.requests[0]["messages"][1]["content"])
        self.assertIn("for your information", self.requests[1]["messages"][1]["content"])
        self.assertIn("binding", self.requests[2]["messages"][1]["content"])
        ledger = api.Ledger(self.root / ".ledger/personal")
        self.assertEqual(ledger.neurons_today(), 123)
        self.assertTrue(all(r["test_only"] and r["source"] == "key" for r in ledger.rows()))
        self.assertEqual(ledger.calls("r1"), 0)
        self.assertIn("cached", self.output.getvalue())
        self.assert_clean()

    def test_offline_uses_no_account_and_cannot_supply_an_answer_to_other_mode(self):
        self.ini.unlink()
        self.execute("--offline")
        self.opener.assert_not_called()
        self.assertIn("sample", self.output.getvalue())
        self.ini.write_text(SETTINGS, encoding="utf8")
        self.execute()
        self.assertEqual(len(self.requests), 3)
        self.assert_clean()

    def test_no_dispatch_on_incomplete_or_ambiguous_settings(self):
        for text in ("", SETTINGS + SETTINGS, SETTINGS + "UNKNOWN=1", SETTINGS.replace("yes", "no"),
                     SETTINGS.replace(ACCOUNT, "invalid"), SETTINGS.replace(DUMMY, "two words")):
            with self.subTest(length=len(text)):
                self.ini.write_text(text, encoding="utf8")
                with self.assertRaises(SystemExit):
                    self.execute()
        self.ini.unlink()
        with self.assertRaises(SystemExit):
            self.execute()
        self.opener.assert_not_called()
        self.assert_clean()

    def test_failures_stop_the_batch_and_are_never_sent_again(self):
        folder = self.root
        for case in ("echo", "refusal", "length", "mismatch", "format", "timeout",
                     "unknown", "allocation", "oversized", "short_error"):
            with self.subTest(case=case), patch.object(run, "ROOT", folder / case):
                self.root = folder / case
                self.root.mkdir()
                self.ini = self.root / ".env"
                self.ini.write_text(SETTINGS, encoding="utf8")
                self.reply = case
                self.requests.clear()
                for _ in range(2):
                    with self.assertRaises(SystemExit) as stopped:
                        self.execute()
                    self.assertNotIn(DUMMY, str(stopped.exception))
                self.assertEqual(len(self.requests), 1)
                self.assertTrue(all(err.closed for err in self.errors))
                self.assert_clean()

    def test_normalize_only_the_checkout_parent(self):
        # Windows may spell a temporary parent with an 8.3 alias.
        inner = self.root / "inner"
        inner.mkdir()
        with patch.object(run, "ROOT", inner / ".."):
            self.execute(count=1)
        self.execute(count=1)
        self.assertEqual(len(self.requests), 1)
        self.assert_clean()

    def test_rejects_an_external_ledger_path(self):
        actual = Path.resolve
        outside = self.root / "elsewhere"

        def redirect(path, *args, **kwargs):
            if path.name == "personal" and path.parent.name == ".ledger":
                return outside
            return actual(path, *args, **kwargs)

        with patch.object(Path, "resolve", redirect), self.assertRaises(SystemExit):
            self.execute(count=1)
        self.opener.assert_not_called()
        self.assertFalse(outside.exists())

    def test_budgets_apply_before_transport(self):
        ledger = api.Ledger(self.root / ".ledger/personal")
        trial.bind(ledger, trial.requests())
        ledger.write(dict(id="other", part="r2_per_month", at=api.now().isoformat(),
                          status="ok", neurons=4999, key="earlier"))
        with self.assertRaises(SystemExit):
            self.execute()
        self.opener.assert_not_called()
        self.assertEqual(ledger.calls("r2_per_month"), 1)
        self.assert_clean()

    def test_rejects_real_request_in_first_batch_and_shared_directory(self):
        folder = self.root / ".ledger/personal"
        ledger = api.Ledger(folder)
        with self.assertRaises(api.Stop):
            api.ask(trial.requests()[0], "r1", ledger, credentials={})
        (folder / ".git").mkdir()
        with self.assertRaises(SystemExit):
            self.execute()
        self.opener.assert_not_called()

    def test_rejects_changed_scenario_in_same_ledger(self):
        self.execute(count=1)
        modified = trial.requests()
        modified[0]["messages"][0]["content"] += " other scenario"
        with patch.object(trial, "requests", return_value=modified), self.assertRaises(SystemExit):
            self.execute()
        self.assertEqual(len(self.requests), 1)
        self.assert_clean()

    def test_trial_contract_accepts_a_local_provider_and_rejects_leaked_text(self):
        ledger = api.Ledger(self.root / "offline")
        with redirect_stdout(self.output):
            trial.check(trial.Trial(ledger))
        self.assertEqual(ledger.calls("r2_per_month"), 3)
        with patch.object(trial.Trial, "decide", return_value=trial.Response(
                api.BUDGET["model"], "complete", '{"reasoning":"private"}', 1, 0)):
            with self.assertRaises(api.Stop):
                trial.check(trial.Trial(ledger))
        self.opener.assert_not_called()

    def test_offline_contract_can_expect_another_fixture_model(self):
        class Example:
            id = "offline_test"

            def decide(self, request):
                return trial.Response("local-fixture", "complete", json.dumps(example_answer(request)), 1, 0)

        with redirect_stdout(self.output):
            trial.check(Example(), model="local-fixture")
            with self.assertRaises(api.Stop):
                trial.check(Example(), model="wrong")
        self.assertEqual({q["model"] for q in trial.requests()}, {"@cf/openai/gpt-oss-120b"})
        self.opener.assert_not_called()

    def test_monthly_cap_for_personal_ledger(self):
        ledger = api.Ledger(self.root / ".ledger/personal")
        for n in range(api.BUDGET["calls_max"]["r2_per_month"]):
            ledger.write(dict(id=str(n), key=str(n), at=api.now().isoformat(), part="r2_per_month",
                              status="ok", neurons=1))
        api.put_new(ledger.dir / "questions.json", trial.requests())
        with self.assertRaises(SystemExit):
            self.execute()
        self.opener.assert_not_called()

    def test_no_implicit_redirect(self):
        self.assertIsNone(api.NoRedirect().redirect_request(None, None, 307, "", {}, "https://example.org"))
