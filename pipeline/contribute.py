"""Offline checks for independent water accounts and mind proposals."""
from __future__ import annotations

from calendar import monthrange
from collections import Counter
import csv
from datetime import date
import json
import math
from pathlib import Path
import re

from pipeline.balance import step
from pipeline.simulate.rules import NAMES, zone

CONFIG = {"id", "name_zh", "source", "unit", "capacity", "opening", "first_date", "last_date"}
DAILY = ("date", "inflow", "release", "overflow", "end_storage", "rain_mm")
TOLERANCE = 1e-6


def read_object(path):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"{path.name} has a duplicate field")
            obj[key] = value
        return obj

    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must contain an object")
    return data


def nonempty(value):
    return isinstance(value, str) and value.strip() == value and bool(value) and value.isprintable()


def as_day(value):
    if nonempty(value) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return date.fromisoformat(value)
    raise ValueError("Use YYYY-MM-DD dates")


def amount(value, label):
    try:
        if type(value) in (int, float) or (isinstance(value, str) and re.fullmatch(
                r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value)):
            number = float(value)
            if math.isfinite(number) and number >= 0:
                return number
    except OverflowError:
        pass
    raise ValueError(f"Expected a finite, nonnegative amount for {label}")


def rows(path, header):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, []) != list(header):
            raise ValueError(f"{path.name} needs the header {','.join(header)}")
        for i, values in enumerate(reader, 2):
            if len(values) != len(header):
                raise ValueError(f"{path.name} row {i} needs {len(header)} fields")
            first, *rest = values
            yield first, {k: amount(v, f"{path.name} row {i} {k}")
                          for k, v in zip(header[1:], rest, strict=True)}


def levels(anchors, day):
    """The first day is one day beyond the previous month-end, including in January."""
    weight = day.day / monthrange(day.year, day.month)[1]
    a, b = anchors[day.month - 2], anchors[day.month - 1]
    if weight == 1:
        return b.copy()
    return {name: a[name] + (b[name] - a[name]) * weight for name in NAMES}


def check_reservoir(folder: Path):
    config = read_object(folder / "config.json")
    if (set(config) != CONFIG or config["unit"] != "10000 m3"
            or not all(nonempty(config[k]) for k in ("id", "name_zh", "source"))
            or not re.fullmatch("[a-z][a-z0-9_]*", config["id"])
            or any(type(config[k]) not in (int, float) for k in ("capacity", "opening"))):
        raise ValueError("Check config.json fields, source, numeric types, ID and unit (10000 m3)")
    cap, initial = (amount(config[k], k) for k in ("capacity", "opening"))
    first, last = (as_day(config[k]) for k in ("first_date", "last_date"))
    if cap <= 0 or initial > cap or first > last:
        raise ValueError("Invalid capacity, opening storage or date range")

    anchors = []
    for month, point in rows(folder / "curve.csv", ("month", *NAMES)):
        if month != str(len(anchors) + 1) or not 0 <= point["severe"] <= point["lower"] <= point["upper"] <= cap:
            raise ValueError("Check the month and severe <= lower <= upper <= capacity in curve.csv")
        anchors.append(point)
    if len(anchors) != 12:
        raise ValueError("Expected 12 month ends")

    stock = initial
    bands = Counter()
    spills = []
    for i, (stamp, record) in enumerate(rows(folder / "daily.csv", DAILY)):
        day = as_day(stamp)
        if (day - first).days != i or day > last:
            raise ValueError(f"Out-of-order, missing or extra day at {stamp}")
        bands[zone(stock, levels(anchors, day))] += 1
        result = step(stock, record["inflow"], record["release"], 0, cap)
        if (result.unserved > TOLERANCE or record["end_storage"] > cap
                or abs(result.overflow - record["overflow"]) > TOLERANCE
                or abs(result.end - record["end_storage"]) > TOLERANCE):
            raise ValueError(f"Check release, overflow and closing storage on {stamp}")
        spills.append(result.overflow)
        stock = result.end
    if len(spills) != (last - first).days + 1:
        raise ValueError(f"The calendar must end on {last.isoformat()}")
    return dict(id=config["id"], days=len(spills), opening=initial, end=stock,
                spill=math.fsum(spills), bands=dict(bands))


# These catch common leading phrases. A contributor still needs to read the role and the paper.
DIRECTION = re.compile(
    r"\b(?:less|more|greater|fewer|most|least|half|double|twice|higher|lower|maximum|minimum|"
    r"zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|"
    r"reserv(?:e|es|ed|ing)|ration(?:s|ed|ing)?|(?:open|close|shut) (?:the )?(?:gates?|sluices?)|"
    r"(?:increas|decreas|rais|minimi[sz]|maximi[sz]|restrict|conserv|withhold|retain|halv|"
    r"hoard|discharg|spill|drain|withdraw|boost|expand|divert|allocat)\w*)\b", re.I)
DOI = re.compile(r"https://doi\.org/10\.[0-9]{4,9}/[a-zA-Z0-9._;()/:+-]+")


def check_mind(path: Path):
    """Read one proposed role. Never register it or prepare a question."""
    from pipeline.llm.rounds import people

    role = read_object(path)
    text = set(people.FIELDS) - {"sources", "order"}
    if set(role) != set(people.FIELDS) or not all(nonempty(role[k]) for k in text):
        raise ValueError("Provide all mind fields and nonempty, single-line text")
    active = people.minds()
    if (path.suffix != ".json" or not re.fullmatch("[a-z]+", role["id"])
            or any(role["id"] == item["id"] or role["name_zh"] == item["name_zh"] for item in active)
            or type(role["order"]) is not int or role["order"] <= max(m["order"] for m in active)):
        raise ValueError("Use a distinct lowercase ID, a new name and an integer after the active minds")
    refs = role["sources"]
    if (role["theory"].casefold() == "none" or not isinstance(refs, list) or not refs
            or any(not isinstance(row, dict) or set(row) != {"cite", "url"}
                   or not all(nonempty(v) for v in row.values()) or not DOI.fullmatch(row["url"])
                   for row in refs)):
        raise ValueError("Explain the theory and provide a citation and https://doi.org/ link")
    errors = people.check_mind(role, path.stem)
    prompt = role["prompt"]
    sentences = re.split(r"(?<=[.!?]) +", prompt)
    if (not 2 <= len(sentences) <= 5 or not re.fullmatch(r"[A-Za-z ,.'’!?()-]+[.!?]", prompt)
            or not all(re.search(r"\byou(?:r)?\b", sentence, re.I) for sentence in sentences)):
        errors.append("use 2 to 5 English sentences, each addressed to you or your")
    if DIRECTION.search(prompt):
        errors.append("remove amounts and directions from the prompt")
    if errors:
        raise ValueError(" / ".join(errors))
    return role
