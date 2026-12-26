"""Open the actual README output in a fresh browser on each hosted test machine."""
from html.parser import HTMLParser
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter


class Landing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.buttons = set()
        self.current = set()
        self.waiting = False
        self.badge = False
        self.mode = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "button" and "disabled" not in fields:
            self.buttons.add(fields.get("data-act"))
        if tag == "a" and fields.get("aria-current") == "page":
            self.current.add(fields.get("href"))
        if fields.get("id") == "startup":
            self.waiting = True
        if tag == "span" and fields.get("class") == "mode":
            self.mode = True

    def handle_endtag(self, tag):
        if tag == "span":
            self.mode = False

    def handle_data(self, data):
        if self.mode and "AI 樣本" in data:
            self.badge = True

    def ready(self):
        return (not self.waiting and self.badge and "#world" in self.current
                and {"start-game", "quick", "go-tour-1"} <= self.buttons)


def browser():
    if os.name == "nt":
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            if os.environ.get(key):
                location = Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe"
                if location.is_file():
                    return str(location)
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium"):
            if path := shutil.which(name):
                return path
    raise SystemExit("The optional hosted browser check needs Chrome or Chromium")


def check(file):
    target = file.resolve(strict=True).as_uri()
    start = perf_counter()
    with TemporaryDirectory(prefix="reservoir-view-") as profile:
        result = subprocess.run(
            [browser(), "--headless", "--disable-background-networking", "--disable-webgl",
             "--disable-gpu", "--disable-extensions", "--force-prefers-reduced-motion",
             "--no-first-run", "--no-default-browser-check", "--user-data-dir=" + profile,
             "--virtual-time-budget=1400", "--dump-dom", target],
            capture_output=True, timeout=40, check=True)
        page = Landing()
        page.feed(result.stdout.decode("utf-8"))
        page.close()
        if not page.ready():
            raise SystemExit(f"{file.name} was missing its navigation, sample badge or play buttons")
    print(f"Opened {file.name} in {perf_counter()-start:.2f}s with all three entry points and the sample label")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    check(web / "dist/index.html")
    check(web / "play.html")
