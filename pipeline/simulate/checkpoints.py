"""Volume checks at the time resolution of the source. All clocks are Taiwan time."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, time, datetime, timezone, timedelta
from fractions import Fraction
from hashlib import sha256
import csv
from pathlib import Path
import re

from .retrospective import number
from .rules import MissingSource, ROOT

PATH = ROOT / "data/annual/checkpoints.csv"
LOCAL = timezone(timedelta(hours=8))
HALF_TENTH = Fraction(1, 20)


@dataclass(frozen=True)
class Point:
    day: date | None
    clock: time | None
    publication: datetime | None
    issue: str
    volume: Fraction | None
    rate: Fraction | None
    capacity: Fraction | None
    kind: str
    source: str
    digest: str

    @property
    def observed(self):
        if self.clock is not None:
            return datetime.combine(self.day, self.clock, LOCAL)
        return None

    def interval(self):
        """Possible denominator at the printed weekly precision. Ignore capped 100%."""
        if self.kind != "weekly" or self.rate >= 100 or self.rate <= HALF_TENTH:
            raise MissingSource("No uncensored weekly proportion")
        return (100 * (self.volume - HALF_TENTH) / (self.rate + HALF_TENTH),
                100 * (self.volume + HALF_TENTH) / (self.rate - HALF_TENTH))


def parse(row):
    if (not row["source"].startswith("https://") or not row["credit"].strip()
            or not re.fullmatch("[0-9a-f]{64}", row["source_sha256"])):
        raise MissingSource("Invalid checkpoint reference")
    p = Point(date.fromisoformat(row["day"]) if row["day"] else None,
              time.fromisoformat(row["time_tw"]) if row["time_tw"] else None,
              datetime.fromisoformat(row["published_tw"]) if row["published_tw"] else None,
              row["issue"], number(row["storage"]), number(row["percent"]),
              number(row["capacity"]), row["kind"], row["source"], row["source_sha256"])
    if p.capacity is not None and p.capacity <= 0:
        raise MissingSource("Invalid control capacity")
    if p.kind == "pool":
        if (p.day or p.clock or p.publication or p.volume is not None or p.rate is not None
                or not p.issue or p.capacity is None):
            raise MissingSource("Capacity reference with an invented date or stock")
        return p
    if p.kind not in ("difference", "weekly", "dated", "timed", "approximate") or not p.day or not p.volume or p.volume < 0:
        raise MissingSource("Missing or invalid reference")
    if p.kind == "timed":
        if (not p.clock or p.clock.tzinfo is not None or not p.publication
                or p.publication.utcoffset() != timedelta(hours=8)
                or p.publication < p.observed):
            raise MissingSource("Invalid observation or publication time")
    elif p.kind == "approximate":
        if (p.clock or not p.publication or p.publication.date() != p.day
                or p.publication.utcoffset() != timedelta(hours=8) or p.rate is None):
            raise MissingSource("Expected an approximate value published on that day")
    elif p.publication or p.clock:
        raise MissingSource("Unverified within-day timestamp")
    if p.rate is not None and not 0 <= p.rate <= 100:
        raise MissingSource("Invalid printed percentage")
    if p.kind == "weekly":
        if (p.rate is None or p.issue != str(p.day) or not row["page"].isdigit()
                or not all(re.fullmatch(r"[0-9]+\.[0-9]", row[k]) for k in ("storage", "percent"))
                or not p.source.startswith("https://cdprc.ey.gov.tw/File/")):
            raise MissingSource("Missing weekly evidence")
    return p


def read(path: Path = PATH, provenance=ROOT / "data/PROVENANCE.csv", *, entry=PATH):
    body = path.read_bytes()
    with path.open(encoding="utf8", newline="") as f:
        points = [parse(row) for row in csv.DictReader(f)]
    if not points or len({(p.day, p.digest) for p in points}) != len(points):
        raise MissingSource("Empty or duplicate cross-checks")
    with provenance.open(encoding="utf8", newline="") as f:
        receipts = [r for r in csv.DictReader(f) if r["path"] == entry.relative_to(ROOT).as_posix()]
    def identity(p):
        clock = f"/{p.clock:%H%M}" if p.clock else ""
        return p.source, p.digest, str(p.day or ""), f"check/{p.kind}/{p.day or p.issue}{clock}"

    expected = Counter(map(identity, points))
    actual = Counter((r["source"], r["source_sha256"], r["last_day"], r["role"]) for r in receipts)
    digest = sha256(body).hexdigest()
    if expected != actual or any(
            r["sha256"] != digest or int(r["rows"]) != len(points) or not r["license"]
            or datetime.fromisoformat(r["downloaded_utc"]).utcoffset() != timedelta(0)
            for r in receipts):
        raise MissingSource("Source or checkpoint digest mismatch")
    return points


def check(point, row):
    """Minimum absolute discrepancy. Daily observations cannot identify an hourly error."""
    day = row.observation
    if (day.day != point.day or day.inflow is None or day.candidate_release is None
            or point.volume is None or min(day.inflow, day.candidate_release) < 0):
        raise MissingSource("No comparable daily observation")
    low = row.opening - number(day.candidate_release)
    high = row.opening + number(day.inflow)
    v = point.volume
    distance = max(low - v, v - high, Fraction())
    limit = min(v / 10, 300)
    compatible = None
    if point.kind == "weekly" and HALF_TENTH < point.rate < 100:
        a, b = point.interval()
        compatible = a <= row.capacity <= b
    if point.kind in ("timed", "approximate") and point.rate is not None:
        # Reports expressed in whole units or to the nearest 0.01 hundred million.
        half = 50 if point.kind == "approximate" else Fraction(1, 2)
        compatible = abs(100 * v - point.rate * row.capacity) <= 100 * half + HALF_TENTH * row.capacity
    if point.capacity is not None:
        compatible = compatible is not False and row.capacity == point.capacity
    return dict(day=str(day.day), time=str(point.clock) if point.clock else None,
                observed=float(v), low=float(low), high=float(high),
                min_error=float(distance), min_pct=float(100 * distance / v),
                limit=float(limit), compatible_pool=compatible,
                ok=distance <= limit and compatible is not False)
