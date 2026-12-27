"""A saved game must be usable offline and impossible to ship as a real run."""

import gzip
from html.parser import HTMLParser
import os
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from pipeline.llm.inputs import example_inputs
from pipeline.llm.example import fake_round
from pipeline.llm.rounds import api, DRY, CHOOSE
from pipeline.llm.site import scan_text
from scripts.ai_round import execute
from scripts.build_site import build, encode, WEB


def page_parts(html):
    """Separate the drawing program from the changing times of an example run."""
    from datetime import datetime
    from pipeline.llm.book import verify

    start = html.index('id="replay">') + len('id="replay">')
    stop = html.index("</script>", start)
    replay = json.loads(html[start:stop])
    if encode(replay) != html[start:stop] or replay["info"]["sample"] is not True:
        raise ValueError("Expected an encoded offline sample")
    for chapter in ("week", "policy"):
        for arm in replay[chapter]["arms"].values():
            verify(arm["records"])

    def normalize(item):
        if isinstance(item, list):
            return [normalize(row) for row in item]
        if not isinstance(item, dict):
            return item
        out = {}
        for key, value in item.items():
            if key in ("at", "received", "locked_at") and value is not None:
                if not isinstance(value, str) or datetime.fromisoformat(value).tzinfo is None:
                    raise ValueError("Expected an execution timestamp")
                out[key] = "recorded"
            elif key in ("record_sha256", "prev_record_sha256"):
                # The validated chains include timestamps. Each fresh run has different hashes.
                out[key] = bool(value)
            else:
                out[key] = normalize(value)
        return out

    return html[:start] + html[stop:], encode(normalize(replay))


class BrowserChecks(unittest.TestCase):
    def test_browser_helpers_resolve_without_installing_a_browser(self):
        """Check the shared helpers even when only the offline suite runs."""
        import ast
        from tests import browser_edges

        for name in ("browser_play.py", "browser_replay.py"):
            path = Path(__file__).with_name(name)
            module = ast.parse(path.read_text("utf8"), filename=name)
            helpers = {node.attr for node in ast.walk(module) if isinstance(node, ast.Attribute)
                       and isinstance(node.value, ast.Name) and node.value.id == "edge"}
            with self.subTest(module=name):
                self.assertTrue(helpers)
                self.assertEqual([], sorted(k for k in helpers if not hasattr(browser_edges, k)))


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        cls.data = example_inputs()
        cls.ledger = api.Ledger(cls.work / "mock-account")
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            cls.pages, _ = execute(cls.data, cls.ledger, cls.work, fixture=fake_round, verbose=False)
            cls.entry = build(cls.work / "site", cls.work / "offline")

    def test_replay_only_removes_exact_empty_historical_slots(self):
        from shutil import copytree
        from scripts.build_site import replay

        with tempfile.TemporaryDirectory() as tmp:
            folder = copytree(self.work / "site", Path(tmp) / "site")
            path = folder / "people/2021-05-25.json"
            doc = json.loads(path.read_text("utf8"))
            empty = [dict(year=y, date=None, status="unavailable",
                          reason=["uncertain_early_curve"]) for y in (2002, 2004)]
            kept = dict(year=2015, date="2015-03-23", status="budget", reason=["core_reserved"])

            def save(rows):
                path.write_text(json.dumps(dict(doc, earlier_weeks=rows)), encoding="utf8")
                return path.read_bytes()

            original = save([*empty, kept])
            result = replay(folder)["people"]
            self.assertEqual(result["earlier_weeks"], [kept])
            self.assertEqual(result["items"], doc["items"])
            self.assertEqual(path.read_bytes(), original)
            for bad in ([*empty], [empty[0], kept], [*empty, dict(kept, date="2015-03-24")],
                        [dict(empty[0], receipt={}), empty[1], kept],
                        [empty[0], dict(empty[1], answer=42), kept],
                        [dict(empty[0], date="2002-03-04")]):
                with self.subTest(rows=bad), self.assertRaises(ValueError):
                    save(bad)
                    replay(folder)

    def test_08_32_all_guesses_in_initial_document(self):
        html = self.entry.read_text("utf8")
        scan_text(html, "index.html")
        self.assertIn("connect-src 'none'", html)
        self.assertNotRegex(html, r"<script[^>]*\bsrc=")
        replay = json.loads(re.search('id="replay">(.+?)</script>', html).group(1))
        self.assertTrue(replay["info"]["sample"])
        self.assertIsNone(replay["week"]["comparison"])
        self.assertEqual(replay["people"], self.pages["people/2021-05-25.json"])
        for k in range(8):
            self.assertTrue(replay["people"]["items"][f"you{k:03b}"]["receipt"]["test_only"])
        self.assertEqual(len(replay["minds"]), len(list((WEB.parent / "minds").glob("*.json"))))
        for key in ["fetch(", "XMLHttpRequest", ".sendBeacon", "document.cookie", "localStorage",
                    "sessionStorage", "indexedDB", "new WebSocket", "navigator.serviceWorker"]:
            self.assertNotIn(key, html)
        self.assertIn("這是模擬的展示作品，不是操作建議，也不是官方水情", html)

    def test_34_direct_starts_have_local_share_art(self):
        class Tags(HTMLParser):
            def __init__(self):
                super().__init__()
                self.tags = {}
                self.key = None

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "meta":
                    self.tags[attrs.get("property", attrs.get("name"))] = attrs.get("content")
                if tag == "body":
                    self.key = attrs.get("data-entry")

        keys = {"world", "choose", "minds", "log", "drought", "rules", "island", "history",
                "method", "about", "system", *(f"tour-{i}" for i in range(1, 10))}
        root = self.entry.parent
        entries = sorted(root.glob("*.html"))
        self.assertEqual(len(entries), len(keys))
        titles = set()
        images = set()
        for path in entries:
            with self.subTest(page=path.name):
                head = Tags()
                head.feed(path.read_text("utf8").split('<main id="app">')[0])
                self.assertIn(head.key, keys)
                self.assertEqual(path.stem, "index" if head.key == "world" else head.key)
                tags = head.tags
                self.assertEqual(tags["twitter:card"], "summary_large_image")
                self.assertIn("樣本", tags["description"])
                self.assertEqual(tags["description"], tags["og:description"])
                self.assertIn("台灣水庫平行世界", tags["og:title"])
                self.assertEqual(tags["og:image"], "cards/"+head.key+".jpg")
                art = (root / tags["og:image"]).read_bytes()
                self.assertEqual(art[:2], b"\xff\xd8")
                self.assertEqual(art[-2:], b"\xff\xd9")
                titles.add(tags["og:title"])
                images.add(art)
        self.assertEqual(len(titles), len(keys))
        self.assertEqual(len(images), len(keys))

    def test_34_no_old_art_or_demo_tools_on_recorded_pages(self):
        from shutil import copytree
        from scripts.share import header, metadata, publish_files

        cards = WEB / "previews"
        pages = metadata(False, cards, "https://example.org/subdir/")
        self.assertNotIn("system", pages)
        self.assertNotIn("樣本", header(pages["choose"]))
        self.assertIn('property="og:url" content="https://example.org/subdir/choose.html"',
                      header(pages["choose"]))
        self.assertNotIn('property="og:url"', header(metadata(True, cards)["world"]))
        if os.name == "posix":
            self.assertTrue(self.entry.stat().st_mode & 0o004)
            self.assertTrue((self.entry.parent / "cards/world.jpg").stat().st_mode & 0o004)
        self.assertEqual(pages["choose"]["image"], "https://example.org/subdir/cards/choose.jpg")
        for value in ("http://example.com/", "//example.com/", "https://example.org/?local/"):
            with self.assertRaises(ValueError):
                metadata(True, cards, value)
        with self.assertRaisesRegex(ValueError, "Demo output"):
            publish_files(self.entry.parent, "", pages, cards)
        with tempfile.TemporaryDirectory() as temp:
            local = copytree(cards, Path(temp) / "covers")
            (local / "world.jpg").write_bytes((local / "choose.jpg").read_bytes())
            with self.assertRaisesRegex(ValueError, "world"):
                metadata(True, local)

    def test_downloadable_demo_shows_observed_water_and_a_sample_guess(self):
        import run
        with tempfile.TemporaryDirectory() as temp, patch.object(run, "ROOT", Path(temp)), \
                patch("socket.socket.connect", side_effect=AssertionError("no network")):
            path = run.demo(show=False)
            html = path.read_text(encoding="utf8")
            data = json.loads(re.search('id="replay">(.+?)</script>', html).group(1))
            from hashlib import sha256
            offline = (WEB / "play.html").read_text(encoding="utf8")
            scan_text(offline, "play.html")
            pages = [[sha256(part.encode()).hexdigest() for part in page_parts(doc)]
                     for doc in (html, offline)]
            self.assertEqual(*pages, "Refresh web/play.html from the current offline demo")
            week = data["week"]
            self.assertTrue(week["sample"])
            self.assertIn("5 月 25 日上午 10 時 15 分", html)
            self.assertIn("該段就留白", html)
            self.assertNotIn("那一年的蓄水都留白", html)
            self.assertTrue(data["people"]["items"]["people"]["receipt"]["test_only"])
            self.assertIsNotNone(week["comparison"])
            self.assertEqual(week["rebuilt"], ["storage"])
            self.assertAlmostEqual(week["comparison"]["release"], 170.45714285714286)
            self.assertEqual(round(week["start"] / week["capacity"] * 100, 1), 8.9)
            self.assertEqual(len(data["policy"]["comparison"]), 308)
            self.assertEqual(sum(a["storage"] is None for a in data["policy"]["comparison"]), 20)
            self.assertTrue(all(a["release"] is not None for a in data["policy"]["comparison"]))
            older = data["people"]["earlier_weeks"]
            self.assertEqual([a["year"] for a in older], [2015])
            self.assertEqual([a.get("date") for a in older], ["2015-03-23"])
            count = len(list(Path(temp).rglob("decisions.sqlite")))
            self.assertEqual(count, 1)
            self.assertEqual(run.demo(show=False).read_text(encoding="utf8"), html)

    def test_07_local_status_exercises_are_absent_from_public_script(self):
        from scripts.build_site import program
        self.assertIn('function systemView()', self.entry.read_text('utf8'))
        published = program(False)
        self.assertNotIn('function systemView()', published)
        self.assertNotIn('const scenarios=', published)
        self.assertIn('function decisionStatus(', published)
        self.assertIn('function replayProblem()', published)

    def test_standalone_credit_and_flat_map_label(self):
        text = self.entry.read_text("utf8")
        footer = text.split("<footer>")[1].split("</footer>")[0]
        self.assertIn("經濟部水利署北區水資源分署", footer)
        self.assertIn("https://web.wra.gov.tw/shihmen/cl.aspx?n=7471", footer)
        self.assertIn("平面示意圖", text)

    def test_quiz_and_minds_must_match_the_saved_questions(self):
        from copy import deepcopy
        from pipeline.llm.rounds import people
        from scripts.build_site import replay
        altered = deepcopy(people.GAME)
        altered["questions"][0]["answers_zh"].reverse()
        with patch.object(people, "GAME", altered), self.assertRaisesRegex(ValueError, "Saved quiz"):
            replay(self.work / "site")
        minds = people.minds()
        minds[0]["name_zh"] += "?"
        with patch.object(people, "minds", return_value=minds), self.assertRaisesRegex(ValueError, "Saved quiz"):
            replay(self.work / "site")

    def test_history_context_joins_match_both_calendars(self):
        from scripts.build_site import replay
        from pipeline.simulate.rules import CURVES
        bundle = replay(self.work / "site")
        self.assertEqual(bundle["history"]["curve"], CURVES["shihmen_2022"]["rows"])
        self.assertEqual(len(bundle["history"]["strip"]["rows"]), 4378)
        self.assertEqual(bundle["history"]["strip"]["last"], "2026-12-26")
        self.assertEqual(bundle["history"]["season"][271], ["2021-05-30", 360.4, 95])
        policy = bundle["policy"]
        self.assertEqual(len(policy["baselines"]["rule"]), 308)
        self.assertEqual(policy["capacity"], [d["capacity"] for d in policy["arms"]["gate"]["days"]])
        self.assertEqual(policy["demand"], [d["demand"] for d in policy["arms"]["gate"]["days"]])
        self.assertNotEqual(policy["baselines"]["rule"][266]["start"], bundle["week"]["start"])

    def test_calendar_rejects_corrupt_baselines_and_invented_stop_dates(self):
        from copy import deepcopy
        from scripts.build_site import context
        week = self.pages["choose/2021-05-25.json"]
        for problem in ("stopped", "shortage", "capacity", "end"):
            policy = deepcopy(self.pages["policy/drought_2020_21.json"])
            if problem == "stopped":
                arm = policy["arms"]["gate"]
                arm["stopped"] = arm["days"][-2]["date"]
                arm["days"].pop()
            elif problem == "capacity":
                policy["capacity"][-1] += 1
            else:
                policy["baselines"]["rule"][22][problem] += 1
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                context(policy, week, False)

    def test_day_mismatch_and_unlabelled_truncation_fail_closed(self):
        from copy import deepcopy
        from scripts.build_site import context
        week = self.pages["choose/2021-05-25.json"]
        policy = self.pages["policy/drought_2020_21.json"]
        for problem in ("missing", "date", "rain", "end"):
            changed = deepcopy(policy)
            rows = changed["arms"]["reference"]["days"]
            if problem == "missing":
                rows.pop()
            elif problem == "date":
                rows[3]["date"] = rows[2]["date"]
            else:
                rows[4][problem] += 1
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                context(changed, week, False)

    def test_31_38_local_review_cannot_emit_a_demo(self):
        target = self.work / "preview"
        with self.assertRaisesRegex(ValueError, r"index\.json"):
            build(self.work / "site", target, preview=True)
        self.assertFalse(target.exists())

    def test_recalculate_locked_days_and_questions_without_transport(self):
        from copy import deepcopy
        from scripts.replay_checks import validate_numbers
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            self.assertEqual(validate_numbers(self.pages, self.data), self.ledger.calls("r1"))
        original = self.pages["people/2021-05-25.json"]["items"]["you000"]
        changed = deepcopy(self.pages)
        item = changed["people/2021-05-25.json"]["items"]["you000"]
        item["receipt"]["status"] = "sent"
        with self.assertRaisesRegex(ValueError, "you000/status"):
            validate_numbers(changed, self.data)
        item["receipt"] = original["receipt"]
        item["amount"] += 10
        with self.assertRaisesRegex(ValueError, "you000/amount"):
            validate_numbers(changed, self.data)
        item["amount"] = original["amount"]
        item["request"]["messages"][-1]["content"] += "?"
        with self.assertRaisesRegex(ValueError, "you000"):
            validate_numbers(changed, self.data)
        changed["people/2021-05-25.json"]["items"]["you000"] = original
        arm = changed["choose/2021-05-25.json"]["arms"]["none"]
        arm["days"][0]["end"] += 0.3
        with self.assertRaisesRegex(ValueError, "none/days"):
            validate_numbers(changed, self.data)
        arm["days"][0] = self.pages["choose/2021-05-25.json"]["arms"]["none"]["days"][0]
        arm["records"][0]["release_per_day"] += 1
        with self.assertRaisesRegex(ValueError, "none/2021-05-25/release"):
            validate_numbers(changed, self.data)

    def test_31_38_release_cannot_emit_a_demo(self):
        target = self.work / "release"
        with self.assertRaisesRegex(ValueError, r"index\.json"):
            build(self.work / "site", target, production=True)
        self.assertFalse(target.exists())

    def test_projection_escapes_the_script_end_and_does_not_change_answers(self):
        data = {"說明": "一個 <字> & </script> 也能保存"}
        text = encode(data)
        self.assertNotIn("<", text)
        self.assertEqual(json.loads(text), data)

    def test_rotated_elevation_has_no_opaque_identifiers(self):
        for name in ("shihmen", "taiwan"):
            path = WEB / "terrain" / f"{name}.json"
            data = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(len(data["z"]), data["w"] * data["h"])
            self.assertTrue(all(type(n) is int for n in data["z"]))
            self.assertLess(len(gzip.compress(path.read_bytes())), 110000)
            scan_text(path.read_text(encoding="utf8"), name)

    def test_27_fresh_interrupted_experiment_matches_unbroken_run(self):
        # Wall times and chained hashes differ. Compare the questions and physical outcomes.
        folder = self.work / "interrupted"
        ledger = api.Ledger(folder / "questions")
        out, first = execute(self.data, ledger, folder, fixture=fake_round, stop_after=6, verbose=False)
        self.assertIsNone(out)
        resumed, rest = execute(self.data, ledger, folder, fixture=fake_round, verbose=False)
        self.assertEqual(len(ledger.rows()), sum(first + rest))
        self.assertEqual([r["key"] for r in ledger.rows()], [r["key"] for r in self.ledger.rows()])
        for name, case in (("choose/2021-05-25.json", CHOOSE), ("policy/drought_2020_21.json", DRY)):
            for arm, line in resumed[name]["arms"].items():
                with self.subTest(case=case, arm=arm):
                    other = self.pages[name]["arms"][arm]
                    for key in ("days", "stats", "stopped"):
                        self.assertEqual(line[key], other[key])
                    for fresh, saved in zip(line["records"], other["records"], strict=True):
                        for key in ("period", "release_per_day", "answer", "checks", "rule_check", "status"):
                            self.assertEqual(fresh[key], saved[key])
