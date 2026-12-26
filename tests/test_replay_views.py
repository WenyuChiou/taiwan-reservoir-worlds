"""Check player expectations in the standard-library suite. Media runs on hosted browsers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from tests import browser_play as game, browser_replay as views


class RecordViews(unittest.TestCase):
    def test_missing_guess_is_open_about_the_gap_instead_of_showing_a_seal(self):
        page = MagicMock()
        page.url = "http://127.0.0.1/index.html#choose"
        locators = {s: MagicMock() for s in (".eyebrow", "#release", ".sealed", ".bars", "#stage", "#replay")}
        page.locator.side_effect = lambda s: locators[s]
        locators[".eyebrow"].inner_text.side_effect = ["1 / 3", "2 / 3", "3 / 3"]
        locators[".sealed"].is_visible.return_value = False
        locators[".bars"].count.return_value = 0
        locators["#stage"].inner_text.return_value = "這組回答沒有有效的猜測。你還是可以放水。"
        locators["#replay"].text_content.return_value = json.dumps({
            "people": {"items": {"you101": {"amount": None, "answer": None}}}})
        with patch.object(game, "act"), patch.object(game, "here"):
            game.answer(page, "101")
            locators[".eyebrow"].inner_text.side_effect = ["1 / 3", "2 / 3", "3 / 3"]
            locators["#stage"].inner_text.return_value = ""
            with self.assertRaises(AssertionError):
                game.answer(page, "101")

    def test_card_rows_distinguish_zero_missing_and_estimated(self):
        doc = {"info": {"sample": True}, "people": {"items": {
            "you101": {"amount": 0}, "people": {"amount": 12}}},
            "week": {"comparison": {"release": 18}, "reference": 21}}
        items = doc["people"]["items"]
        def rows():
            return game.card_rows(doc, 159, "101")

        self.assertEqual(rows()[1:], [("AI 猜你", 0, "樣本"), ("當年的水庫人員", 18, "真的紀錄 · 推估")])
        items["you101"]["amount"] = None
        self.assertEqual(rows()[1:], [("當年的水庫人員", 18, "真的紀錄 · 推估"), ("AI 猜水庫人員", 12, "樣本")])
        items["people"]["amount"] = None
        self.assertEqual(rows()[-1], ("照規線放水", 21, "規線試算"))
        self.assertEqual(rows()[0], ("你的選擇", 159, "我選的"))

    def test_only_offline_examples_can_be_changed(self):
        html = (game.ROOT / "web/play.html").read_text("utf8")
        self.assertTrue(views.read_bundle(html, True)["info"]["sample"])
        with self.assertRaisesRegex(ValueError, "mode"):
            views.read_bundle(html, False)
        damaged = views.read_bundle(views.gaps(html), True)
        items = damaged["people"]["items"]
        self.assertIsNone(items["you101"]["amount"])
        self.assertIsNone(items["people"]["amount"])
        self.assertEqual(items["you000"]["amount"], 0)
        self.assertEqual(sum(v["amount"] is None for v in items.values()), 3)
        for part in ("info", "week", "policy", "reservoirs", "people"):
            payload = {name: {"sample": name != part} for name in damaged}
            with self.subTest(part=part), self.assertRaisesRegex(ValueError, "mode"):
                views.gaps('<script id="replay">' + json.dumps(payload) + '</script>')

    def test_recorded_path_never_uses_the_example(self):
        with TemporaryDirectory() as temp, patch.object(views, "ROOT", Path(temp)), \
                patch.object(views, "build") as build:
            out = Path(temp) / "checked"
            with self.assertRaises(FileNotFoundError):
                views.candidate(out)
            build.assert_not_called()
            with patch.object(views.footage, "preflight") as guard:
                for verified in (False, True):
                    guard.return_value = verified
                    views.candidate(out)
                    guard.assert_called_with(Path(temp) / "data/recorded/r1")
                    build.assert_called_with(Path(temp) / "data/recorded/r1", out,
                                             production=verified, preview=not verified)
                guard.side_effect = ValueError("missing receipt")
                build.reset_mock()
                with self.assertRaisesRegex(ValueError, "missing receipt"):
                    views.candidate(out)
                build.assert_not_called()
            self.assertFalse(out.exists())

    def test_tour_keeps_nine_routes_when_the_first_gate_decision_is_missing(self):
        rows = [{"period": {"from": day}} for day in ("2020-09-01", "2020-10-13")]
        for records in (rows, rows[:1], rows[1:], []):
            with self.subTest(records=records):
                steps = game.edge.story_views(records)
                self.assertEqual(len(steps), 9)
                self.assertEqual(steps[2:4], ["before", "record"] if rows[0] in records
                                 else ["absent", "absent"])
                self.assertEqual(steps[4:], ["guideWeek", "river", "guideWeek", "four", "trial"])
