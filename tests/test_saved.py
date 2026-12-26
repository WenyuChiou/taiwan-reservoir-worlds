"""Keep a local preview as strict about data provenance as a publishable build."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline.llm.rounds import MODEL
from pipeline.llm.site import PATHS, real, review
from pipeline.simulate.rules import CURVES
from scripts.build_site import build


class ReceiptChecks(unittest.TestCase):
    def test_a_pending_or_unidentified_receipt_is_not_a_result(self):
        for status in (None, "sent", "wrong_model", "ok", "failed", "http 403"):
            item = dict(source="outbox", status=status, model_returned=MODEL, test_only=False)
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "record"):
                real(item, {MODEL}, "record")

    def test_terminal_unanswered_attempt_does_not_become_a_valid_decision(self):
        # A closed error can explain a missing answer. No caller is created.
        receipt = dict(source="outbox", status="http 408", key="a"*64, test_only=False,
                       at="2026-01-01T00:00:00+00:00", received="2026-01-01T00:01:00+00:00",
                       neurons=120)
        real(receipt, {MODEL}, "transport")
        for change in ({"received": "wrong"}, {"status": "sent"}, {"key": "bad"},
                       {"received": "2025-01-01T12:00:00+00:00"}, {"neurons": -1}, {"neurons": 0},
                       {"status": "ok"}, {"test_only": True}, {"source": "mock"}):
            with self.subTest(fields=change), self.assertRaisesRegex(ValueError, "transport"):
                real({**receipt, **change}, {MODEL}, "transport")

    def test_nested_approvals_stay_mandatory_in_a_preview(self):
        pages = {k: dict(track=t, label_zh="test", sources=[], rebuilt=[], sample=False,
                         rule_note="規線還沒有人工核對", rule_verified=False) for k, t in PATHS.items()}
        with patch.dict(CURVES, verified=False):
            for key, bad in (("test_only", True), ("rule_verified", False), ("verified", False),
                             ("provider", "mock"), ("model", "mock-v1"), ("public_ok", False),
                             ("sample", True), ("sample", None)):
                changed = deepcopy(pages)
                changed["reservoirs.json"]["extra"] = [{key: bad}]
                with self.subTest(field=key), self.assertRaisesRegex(ValueError, r"reservoirs\.json/extra"):
                    review(changed, production=False, preview=True)
            for change in ({"rule_note": ""}, {"rule_verified": None}, {"rule_verified": True}):
                changed = deepcopy(pages)
                changed["index.json"].update(change)
                with self.assertRaisesRegex(ValueError, r"index\.json"):
                    review(changed, production=False, preview=True)
            with self.assertRaisesRegex(ValueError, "unchecked"):
                review(pages, production=True)

    def test_conflicting_flags_fail_before_reading_records(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "site"
            with self.assertRaisesRegex(ValueError, "mutually exclusive"):
                build("missing", dest, production=True, preview=True)
            self.assertFalse(dest.exists())

    def test_public_demand_is_numeric_and_never_an_approval(self):
        pages = {key: dict(track=track, label_zh="unit", sources=[], rebuilt=[], sample=False,
                           rule_note="規線還沒有人工核對", rule_verified=False)
                 for key, track in PATHS.items()}
        field = dict(name="planned_demand_per_day", value=dict(public=53.1, farm=34.3),
                     masked=dict(public=64.8, farm=41.8))
        # Keep a sample sentinel after the numeric field. No mock data may emerge as recorded.
        record = dict(input={"fields": [field]}, sample=True)
        pages["choose/2021-05-25.json"]["arms"] = {"gate": {"records": [record]}}
        with patch.dict(CURVES, verified=False):
            with self.assertRaisesRegex(ValueError, "records/0/sample: sample record"):
                review(pages, production=False, preview=True)
            field["value"]["public"] = False
            with self.assertRaisesRegex(ValueError, "value/public: missing approval"):
                review(pages, production=False, preview=True)
            pages["reservoirs.json"]["items"] = [{"public": 1, "farm": 44}]
            with self.assertRaisesRegex(ValueError, "items/0/public: missing approval"):
                review(pages, production=False, preview=True)

    def test_guesses_need_verifiable_usage_and_a_valid_answer(self):
        from pipeline.llm.inputs import example_inputs
        from scripts.replay_checks import check_amount
        from pipeline.llm.rounds import people
        inputs = example_inputs()
        item = dict(answer={"guess_per_day": 70, "because_zh": "測試"},
                    amount=inputs.volume(70), request=people.request("test", "unit", people.GUESS),
                    receipt=dict(status="ok", usage_verified=True))

        def check():
            check_amount(item, "guess_per_day", inputs, lambda *args: None, "people/earlier")

        check()
        item["receipt"]["usage_verified"] = False
        with self.assertRaisesRegex(ValueError, "earlier"):
            check()
        item["receipt"]["usage_verified"] = True
        for value, reason in ((-5, "測試"), (55, " ")):
            item["answer"].update(guess_per_day=value, because_zh=reason)
            item["amount"] = inputs.volume(value)
            with self.assertRaisesRegex(ValueError, "earlier"):
                check()
