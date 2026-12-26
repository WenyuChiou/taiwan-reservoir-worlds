"""Check the recorded layout with inert test bytes, never a model response."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from scripts import share


class OutputBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = share.WEB / "previews"
        cls.pages = share.metadata(False, cls.cards)
        cls.body = '<!-- SOCIAL --><body data-entry="">Layout fixture only</body>'

    def emit(self, dest):
        return share.publish_files(dest, self.body, self.pages, self.cards)

    def test_an_unrelated_page_cannot_hitch_a_ride(self):
        with TemporaryDirectory() as temp:
            output = Path(temp)
            saved = output / "yesterday.html"
            saved.write_bytes(b"offline sample")
            with self.assertRaisesRegex(ValueError, "empty"):
                self.emit(output)
            self.assertEqual(list(output.iterdir()), [saved])
            self.assertEqual(saved.read_bytes(), b"offline sample")

    def test_nested_leftovers_are_not_overwritten(self):
        with TemporaryDirectory() as temp:
            output = Path(temp)
            (output / "cards").mkdir()
            saved = output / "cards/world.jpg"
            saved.write_bytes(b"keep this")
            with self.assertRaisesRegex(ValueError, "empty"):
                self.emit(output)
            self.assertEqual(saved.read_bytes(), b"keep this")
            self.assertFalse((output / "index.html").exists())

    def test_a_successful_return_requires_exact_bytes_and_no_other_files(self):
        original = share.write
        for incident in ("extra", "picture", "page"):
            with self.subTest(incident=incident), TemporaryDirectory() as temp:
                output = Path(temp) / "review"

                def fault(path, data):
                    original(path, data)
                    if path.name == "index.html":
                        target = {"extra": "old.html", "picture": "cards/history.jpg",
                                  "page": "history.html"}[incident]
                        (output / target).write_bytes(b"unexpected")

                with patch.object(share, "write", fault), self.assertRaisesRegex(ValueError, "output"):
                    self.emit(output)

    def test_new_and_empty_folders_accept_exactly_nineteen_pairs(self):
        with TemporaryDirectory() as temp:
            for name in ("empty", "new"):
                output = Path(temp) / name
                if name == "empty":
                    output.mkdir()
                self.assertEqual(self.emit(output), output / "index.html")
                self.assertEqual(len(list(output.glob("*.html"))), 19)
                self.assertEqual(len(list((output / "cards").iterdir())), 19)
                self.assertFalse((output / "system.html").exists())
                self.assertFalse((output / "cards/system.jpg").exists())

    def test_unlisted_or_missing_route_is_rejected_before_writing(self):
        for change in ("missing", "unlisted", "duplicate"):
            with self.subTest(change=change), TemporaryDirectory() as temp:
                dest = Path(temp) / "review"
                pages = self.pages.copy()
                if change == "missing":
                    del pages["history"]
                elif change == "unlisted":
                    pages["more"] = pages["world"]
                else:
                    pages["history"] = pages["world"]
                with self.assertRaisesRegex(ValueError, "routes"):
                    share.publish_files(dest, self.body, pages, self.cards)
                self.assertFalse(dest.exists())
