"""One time scale and one stock/flow convention across the bundled questions."""
from pathlib import Path
import unittest

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"


class Quantities(unittest.TestCase):
    def test_daily_accounting(self):
        for name in ("mind_v1", "guess_people_v1", "guess_you_v1", "system_v2", "system_v3"):
            with self.subTest(name=name):
                text = (PROMPTS / f"{name}.txt").read_text(encoding="utf-8")
                self.assertIn("Storage and capacity are in 10,000 m3", text)
                self.assertIn("in 10,000 m3 per day", text)
                self.assertIn("actual release cannot exceed available water", text)
                self.assertIn("above capacity spills", text)
                self.assertIn("same request", text)
                if not name.startswith("system_"):
                    self.assertIn("seven days", text)
                self.assertNotIn("All volumes", text)

    def test_mind_explanation_is_public_facing(self):
        text = (PROMPTS / "mind_v1.txt").read_text(encoding="utf-8")
        self.assertIn("explanation addressed to the audience", text)
        self.assertNotIn("goes through your head", text)
