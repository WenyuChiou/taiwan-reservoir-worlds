"""Build the historical strip solely from observed flows and reconciled years."""
from __future__ import annotations

import csv
from datetime import date
from hashlib import sha256
import json
import math
from urllib.parse import urlsplit

from pipeline.period import FIRST, LAST
from pipeline.simulate.calendar_audit import verified
from pipeline.simulate.effective import review
from pipeline.simulate.history import read_days
from pipeline.simulate.rules import ROOT

FILE = "data/context/shimen-events.json"
DOMAINS = {"www.moa.gov.tw", "www.wra.gov.tw", "www.ey.gov.tw", "web.wra.gov.tw",
           "ec.ltn.com.tw", "news.pts.org.tw", "www.cna.com.tw"}


def event_day(item):
    year_month = len(item["date"]) == 7
    day = date.fromisoformat(item["date"] + ("-01" if year_month else ""))
    if not FIRST <= day <= LAST or (year_month and item.get("milestone") != "決議月份"):
        raise ValueError("Invalid event date or resolution")
    if not item["title"].strip() or not item["sources"]:
        raise ValueError("Missing event title or source")
    for caption, url in item["sources"]:
        addr = urlsplit(url)
        if not caption.strip() or addr.scheme != "https" or addr.netloc not in DOMAINS or not addr.path:
            raise ValueError("Missing or unsupported source")
    stop = date.fromisoformat(item["end"]) if "end" in item else day
    if not day <= stop <= LAST:
        raise ValueError("Event end does not match its start")
    if "pause" in item and not day < date.fromisoformat(item["pause"]) < stop:
        raise ValueError("Invalid pause")
    if "announced" in item and not FIRST <= date.fromisoformat(item["announced"]) <= day:
        raise ValueError("Announcement outside history or after its effective date")
    if item["kind"] == "storm":
        if year_month or day == stop or any(not math.isfinite(item[k]) or item[k] <= 0
                                            for k in ["peakIn", "peakOut", "rain"]):
            raise ValueError("Unusable storm data")
    elif item["kind"] not in {"farm", "city"} or not item["fact"].strip():
        raise ValueError("Unsupported event")
    return day


def events():
    raw = (ROOT / FILE).read_bytes()
    digest = sha256(raw).hexdigest()
    items = json.loads(raw)
    days = [event_day(item) for item in items]
    expected = {(item["date"], url) for item in items for _, url in item["sources"]}
    with (ROOT / "data/PROVENANCE.csv").open(encoding="utf8", newline="") as f:
        refs = [r for r in csv.DictReader(f) if r["path"] == FILE]
    if (len(days) != 10 or days != sorted(days) or len(set(days)) != len(days)
            or len(refs) != len(expected) or any(r["sha256"] != digest or int(r["rows"]) != len(items)
                                                 for r in refs)
            or {(r["role"].split("/")[1], r["source"]) for r in refs} != expected):
        raise ValueError("Historical event or reference changed")
    return items


def strip():
    reports, _, selection = verified()
    effective = review(reports)
    # The day is an integer offset, not local midnight on the visitor's computer.
    rows = []
    errors, supported, details = {}, {}, {}
    for year, result in reports.items():
        if not result.report["ok"]:
            errors[str(year)] = result.report["failures"]
            if result.history:
                raise ValueError("Failed year has a water level")
        else:
            details[str(year)] = [dict(first=f["first"], last=f["last"], count=len(f["checks"]))
                                  for f in result.report["spans"] if not f["failures"]]
            supported.update({r.observation.day: r for r in result.history})
    for obs in read_days(FIRST, LAST):
        day = obs.day
        row = [obs.rain_mm, obs.inflow, obs.candidate_release, None, None]
        replay = supported.get(day)
        if replay is not None:
            # A reference capacity is not a physical cut-off. Preserve the annual audit bound.
            if replay.observation != obs or not 0 <= 20 * replay.closing <= 21 * replay.capacity:
                raise ValueError(f"Reconstruction mismatch on {day}")
            row[3:] = [round(float(replay.closing), 5), float(replay.capacity)]
        rows.append(row)
    return dict(first=FIRST.isoformat(), last=LAST.isoformat(), events=events(),
                rows=rows, errors=errors, coverage=details,
                readings=[{k: c[k] for k in ("day", "time", "volume", "kind", "source",
                                               "published", "min_error", "method")}
                          for c in effective["controls"]],
                picks=[dict(year=p["year"], date=p["date"]) for p in selection["weeks"]])
