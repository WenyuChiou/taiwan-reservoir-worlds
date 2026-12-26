"""Ledger invariants. All replies and transports are local doubles."""
import datetime as dt
import json
import tempfile
import unittest
from unittest.mock import patch

import ask_ai as api
from test_starter import Fake, reply, DRY
import prompt


def question(size=1):
    body = prompt.body(prompt.messages(DRY["state"], "must", DRY["rule"]), api.BUDGET)
    body["messages"][1]["content"] += "題" * size
    return body


class Reservation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = api.Ledger(self.temp.name)

    def queue(self, body):
        with self.assertRaises(api.Waiting):
            api.ask(body, "r1", self.ledger, send=api.outbox)
        return list((self.ledger.dir / "outbox").glob("*.json"))

    def test_tampered_body_cannot_be_recorded(self):
        path, = self.queue(question())
        row = json.loads(path.read_text("utf-8"))
        row["body"]["messages"][0]["content"] += "change"
        path.write_text(json.dumps(row), "utf-8")
        with self.assertRaises(api.Stop):
            api.record(path.stem, reply()[1], self.ledger)
        self.assertEqual(self.ledger.calls("r1"), 0)

    def test_previous_reservations_count_their_own_size(self):
        heavy, light = question(1800), question()
        used = 5000 - 2 * api.worst_case(light) - 1
        self.ledger.write(dict(id="prior", part="r1", status="ok",
                               at=api.now().isoformat(), neurons=used))
        self.assertEqual(len(self.queue(heavy)), 1)
        self.assertEqual(len(self.queue(light)), 1)

    def test_queued_questions_survive_a_restart(self):
        path, = self.queue(question())
        api.clear_outbox(self.ledger)
        self.assertTrue(path.is_file())

    def test_broken_usage_is_not_a_refund(self):
        path, = self.queue(question())
        api.record(path.stem, reply(n=-100)[1], self.ledger)
        self.assertGreaterEqual(self.ledger.neurons_today(), api.worst_case(question()))

    def test_failure_before_result_never_reissues(self):
        f = Fake(lambda _: (_ for _ in ()).throw(InterruptedError()))
        for _ in range(2):
            with self.assertRaises((InterruptedError, api.Stop)):
                api.ask(question(), "r1", self.ledger, send=f)
        self.assertEqual(f.n, 1)

    def test_oversized_answer_stops_before_dispatch(self):
        f = Fake(reply())
        with self.assertRaises(api.Stop):
            api.ask(dict(question(), max_tokens=2001), "r1", self.ledger,
                    send=f, sleep=lambda _: None)
        self.assertEqual(f.n, 0)

    def test_only_one_claim_and_failed_dispatch_counts(self):
        path, = self.queue(question())
        api.claim(path.stem, self.ledger)
        with self.assertRaises(api.Stop):
            api.claim(path.stem, self.ledger)
        api.record(path.stem, {}, self.ledger, status=503)
        for _ in range(3):
            with self.assertRaises(api.CallFailed):
                api.ask(question(), "r1", self.ledger, send=api.outbox)
        self.assertEqual(self.ledger.calls("r1"), 1)
        self.assertFalse(path.exists())

    def test_midnight_and_allocation_stop(self):
        path, = self.queue(question())
        api.claim(path.stem, self.ledger)
        nxt = api.now() + dt.timedelta(days=1)
        with patch.object(api, "now", return_value=nxt):
            self.assertGreater(self.ledger.neurons_today(), 0)
            with self.assertRaises(api.DailyStop):
                api.record(path.stem, {"error_codes": [3036]}, self.ledger, status=429)
            with self.assertRaises(api.DailyStop):
                self.queue(question(2))
        with patch.object(api, "now", return_value=nxt + dt.timedelta(days=1)):
            self.assertEqual(len(self.queue(question(2))), 1)

    def test_no_fabrication_or_unclaimed_import_in_shared_storage(self):
        path, = self.queue(question())
        (self.ledger.dir / ".git").mkdir()
        with self.assertRaises(api.Stop):
            api.record(path.stem, reply()[1], self.ledger)
        with self.assertRaises(api.Stop):
            api.ask(question(), "r1", self.ledger, send=Fake(reply()), source="outbox")
        self.assertEqual(self.ledger.calls("r1"), 0)

    def test_no_direct_first_batch_and_no_traversal(self):
        with patch.object(api, "secrets", side_effect=AssertionError()):
            with self.assertRaises(api.Stop):
                api.ask(question(), "r1", self.ledger)
        with self.assertRaises(api.Stop):
            api.record("../other", reply()[1], self.ledger)

    def test_http_transport_with_local_fake_server_only(self):
        import http.server
        import threading
        import urllib.request

        seen = []

        class FakeServer(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(reply()[1]).encode())

            def log_message(self, *args):
                pass

        with http.server.HTTPServer(("127.0.0.1", 0), FakeServer) as server:
            server.timeout = 3
            thread = threading.Thread(target=server.handle_request, daemon=True)
            thread.start()
            endpoint = "http://127.0.0.1:" + str(server.server_port)
            http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def local_only(req, timeout):
                self.assertTrue(req.full_url.endswith("/ai/v1/chat/completions"))
                self.assertEqual(req.get_header("Authorization"), "Bearer local-dummy")
                req.full_url = endpoint
                return http.open(req, timeout=3)

            with patch.object(api, "secrets", return_value=("local-dummy", "local")), \
                    patch.object(api.urllib.request, "build_opener") as builder:
                builder.return_value.open.side_effect = local_only
                _, meta = api.ask(question(), "key", self.ledger, sleep=lambda _: None)
            thread.join(4)
            self.assertEqual(seen, [question()])
            self.assertEqual(meta["neurons"], 57)
            text = "".join(f.read_text("utf-8") for f in self.ledger.dir.rglob("*") if f.is_file())
            self.assertNotIn("local-dummy", text)
            self.assertNotIn("SECRET THOUGHT", text)

    def test_changed_content_and_wrong_model_cannot_be_replayed(self):
        path, = self.queue(question())
        api.record(path.stem, reply()[1], self.ledger)
        saved = self.ledger.dir / "answers" / path.name
        value = json.loads(saved.read_text("utf-8"))
        value["content"] = "{}"
        saved.write_text(json.dumps(value), "utf-8")
        with self.assertRaises(api.Stop):
            api.cached(question(), self.ledger)
        path, = self.queue(question(2))
        with self.assertRaises(api.Stop):
            api.record(path.stem, reply(model="other")[1], self.ledger)
        with self.assertRaises(api.Stop):
            self.queue(question(3))

    def test_cli_cannot_authorize_detached_dispatch(self):
        import os
        path, = self.queue(question())
        with patch.dict(os.environ, {"AI_LEDGER_DIR": self.temp.name}), self.assertRaises(api.Stop):
            api.main(["ask_ai.py", "claim", path.stem])
        self.assertEqual(self.ledger.calls("r1"), 0)

    def test_malformed_or_extra_analysis_is_never_saved_or_echoed(self):
        import drought
        bad = ["<reasoning_content>private-draft</reasoning_content>",
               json.dumps({**json.loads(reply()[1]["choices"][0]["message"]["content"]),
                           "explanation": {"analysis": "private-draft"}}),
               '{"less":{"downside_zh":"<think>private-draft</think>"}}']
        for index, content in enumerate(bad):
            with self.subTest(index=index):
                calls = []
                def respond(body):
                    calls.append(body)
                    code, data = reply("own", own=140)
                    if len(calls) == 1:
                        data["choices"][0]["message"]["content"] = content
                    return code, data

                state = {**DRY["state"], "storage_now": 2300 + index}
                decision = drought.decide(state, "must", DRY["rule"], "r1", self.ledger,
                                          send=respond, sleep=lambda _: None)
                self.assertEqual(len(calls), 2)
                self.assertEqual(decision["release"], 140)
                self.assertNotIn("private-draft", json.dumps(calls))
                self.assertNotIn("private-draft", "".join(f.read_text("utf-8") for f in
                                 self.ledger.dir.rglob("*") if f.is_file()))
