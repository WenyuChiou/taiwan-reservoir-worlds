"""Build a second, fictional case from the guide without touching the live case."""
from datetime import date
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import unittest

from pipeline.contribute import check_mind, check_reservoir, levels
from pipeline.llm.rounds import people
from pipeline.simulate.rules import curve

ROOT = Path(__file__).resolve().parents[1]
BROOK = ROOT / "fixtures/brook"
MIND = ROOT / "minds/proposals/cue.json"


class Contribute(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        for path in ("config.json", "curve.csv", "daily.csv"):
            shutil.copyfile(BROOK / path, self.root / path)

    def command(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-X", "utf8", "run.py", *args], cwd=ROOT,
                              encoding="utf-8", capture_output=True, timeout=30)
        text = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0 if ok else 2, text)
        self.assertNotIn("Traceback", text)
        return text

    def test_follows_both_guides_with_no_external_data(self):
        start = perf_counter()
        for example, guide in (("check-reservoir fixtures/brook", "reservoir"),
                               ("check-mind minds/proposals/cue.json", "mind")):
            page = (ROOT / f"docs/add-a-{guide}.md").read_text(encoding="utf8")
            self.assertIn("python run.py " + example + "\n", page)
            self.assertIn("OK", self.command(*example.split()))
        config = json.loads((self.root / "config.json").read_text(encoding="utf8"))
        config.update(id="pool", name_zh="池塘", capacity=130)
        (self.root / "config.json").write_text(json.dumps(config), encoding="utf8")
        daily = self.root / "daily.csv"
        rows = daily.read_text(encoding="utf8").replace(",10,120,", ",0,130,").replace(",113,", ",123,")
        daily.write_text(rows, encoding="utf8")
        text = self.command("check-reservoir", self.root)
        for term in ("pool", "4 days", "123", "overflow 0"):
            self.assertIn(term, text)
        self.assertLess(perf_counter() - start, 3600)
        self.assertEqual(len(people.minds()), 4)
        self.assertNotIn("cue", [m["id"] for m in people.minds()])

    def test_full_balance_includes_leap_day_spill_and_calendar_levels(self):
        result = check_reservoir(BROOK)
        self.assertEqual((result["opening"], result["end"], result["spill"]), (65, 113, 10))
        self.assertEqual(result["bands"], {"upper_to_lower": 1, "lower_to_severe": 1,
                                           "below_severe": 1, "above_upper": 1})
        # Match the simulator on its own calendar including the year boundary.
        month_ends = [curve(date(2024, n, last)) for n, last in
                      enumerate([31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], 1)]
        for day in ("2024-01-01", "2024-02-28", "2024-02-29", "2023-02-28",
                    "2023-03-01", "2024-12-31", "2024-12-01"):
            when = date.fromisoformat(day)
            for name, value in levels(month_ends, when).items():
                self.assertAlmostEqual(value, curve(when)[name])

    def test_cli_preserves_fractional_volumes_for_manual_comparison(self):
        cfg = self.root / "config.json"
        case = json.loads(cfg.read_text(encoding="utf8"))
        case.update(capacity=12500.67, last_date="2024-02-29")
        cfg.write_text(json.dumps(case), encoding="utf8")
        daily = self.root / "daily.csv"
        lines = daily.read_text(encoding="utf8").splitlines()
        lines[3] = "2024-02-29,12500.67,7,16,12500.67,36.5"
        daily.write_text("\n".join(lines[:4]) + "\n", encoding="utf8")
        self.assertIn("end 12500.67 / overflow 16", self.command("check-reservoir", self.root))

    def test_rejects_missing_duplicate_or_extra_days_and_malformed_cells(self):
        path = self.root / "daily.csv"
        good = path.read_text(encoding="utf8")
        rows = good.splitlines(keepends=True)
        for bad in ("".join(rows[:3] + rows[4:]), "".join(rows[:-1]), good + rows[-1],
                    good.replace("02-29", "02-28"), good.replace("02-29", "02-30"),
                    good.replace("2024-02-29", "20240229"), good.replace("rain_mm", "rain"),
                    good.replace("36.5", ""), good.replace("36.5", "nan"), good.replace("36.5", "-1"),
                    good.replace("36.5", "0,37"), good.replace("7,10,120", "7,0,120"),
                    good.replace("33,0,23", "80,0,0"), good.replace(",113,", ",112.999,"),
                    good.replace("4,16", "4,-16"), good.replace("36.5", "1e999")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path.write_text(bad, encoding="utf8")
                check_reservoir(self.root)
        self.command("check-reservoir", self.root, ok=False)
        self.command("check-reservoir", self.root / "absent", ok=False)

    def test_rejects_curve_order_wrong_units_unknown_keys_and_overflowed_values(self):
        path = self.root / "curve.csv"
        good = path.read_text(encoding="utf8")
        for bad in (good.replace("55,25", "24,25"), good.replace("2,95,", "1,95,"),
                    good.replace("2,95,", "2,121,"), good.replace("2,95,", "2,nan,"),
                    good.replace("2,95,", "2.0,95,"), good.split("12,88")[0]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path.write_text(bad, encoding="utf8")
                check_reservoir(self.root)
        path.write_text(good, encoding="utf8")
        path = self.root / "config.json"
        config = json.loads(path.read_text(encoding="utf8"))
        for patch in (dict(unit="cms"), dict(opening=True), dict(capacity=64), dict(opening=-1),
                      dict(opening=2**2000), dict(source=" "), dict(name_zh=[]), dict(id="../x"),
                      dict(capacity=float("nan")), dict(last_date="2023-01-01"), dict(off=0)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                path.write_text(json.dumps({**config, **patch}), encoding="utf8")
                check_reservoir(self.root)
        path.write_text('{"id":"different",' + json.dumps(config)[1:], encoding="utf8")
        self.assertIn("duplicate", self.command("check-reservoir", self.root, ok=False).lower())

    def test_mind_requires_distinct_identity_traceable_source_and_neutral_words(self):
        original = json.loads(MIND.read_text(encoding="utf8"))
        self.assertEqual(check_mind(MIND)["id"], "cue")
        for candidate in MIND.parent.glob("*.json"):
            with self.subTest(file=candidate.name):
                check_mind(candidate)
        path = self.root / "cue.json"
        neutral = "You check the reservoir. You consider a rational explanation for past decisions."
        path.write_text(json.dumps({**original, "prompt": neutral}), encoding="utf8")
        with self.subTest(prompt=neutral):
            self.assertEqual(check_mind(path)["prompt"], neutral)
        for patch in (dict(order=1), dict(order=True), dict(id="cue2"), dict(id="habit"),
                      dict(prompt="You decide."), dict(prompt="You may decide. You cut demand."),
                      dict(prompt="You choose. You halve demand."),
                      dict(prompt="You choose. You open the gates fully."),
                      dict(prompt="You know this. You use 20 units."),
                      dict(prompt="You choose. You prefer a higher flow."),
                      dict(prompt="You choose. You prefer fewer withdrawals."),
                      dict(prompt="You consider evidence. You always use half."),
                      dict(prompt="You choose. You let 放水 guide you."), dict(careful_zh="  "),
                      dict(name_zh="名字太長放不下了"), dict(theory=None), dict(prompt=10),
                      dict(theory="none", sources=[]), dict(sources=[]), dict(sources=[{}]),
                      dict(sources=[{"cite": "author", "url": "https://doi.org.evil/10.1/a"}]),
                      dict(sources=[dict(cite="Paper", url="https://doi.org/invalid")])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                path.write_text(json.dumps({**original, **patch}), encoding="utf8")
                check_mind(path)
        path.write_text("[]", encoding="utf8")
        self.command("check-mind", path, ok=False)
        self.assertEqual(len(people.minds()), 4)


if __name__ == "__main__":
    unittest.main()
