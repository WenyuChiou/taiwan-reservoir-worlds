"""Operating curves, demand and units for the reservoir case."""
from __future__ import annotations

from bisect import bisect_right
from calendar import isleap, monthrange
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import json
from pathlib import Path

from pipeline.balance import finite, linked_addition

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
CURVES = json.loads((CONFIG / "rule_curves.json").read_text(encoding="utf-8"))
CASE = json.loads((CONFIG / "reservoirs.json").read_text(encoding="utf-8"))
RULE_NOTE = "" if CURVES["verified"] else "規線還沒有人工核對"
NAMES = ("upper", "lower", "severe")


class MissingSource(ValueError):
    """Required evidence is unavailable. No numerical fallback is implied."""


def volume(cms: float) -> float:
    finite(cms)
    return cms * 8.64


def linked_inflow(recorded_inflow, human_up, line_up):
    return linked_addition(recorded_inflow, human_up, line_up, **CASE["transfer"])


def historical_version(day: date, name: str = "shihmen") -> str:
    for interval in CURVES["which_curve_when"][name]:
        if (day >= date.fromisoformat(interval["from"])
                and (interval["to"] is None or day <= date.fromisoformat(interval["to"]))):
            return interval["use"]
    raise MissingSource(f"No historical rule for {name} at {day}")


@lru_cache(maxsize=16)
def _anchors(version: str, year: int):
    config = CURVES[version]
    if not config.get("rows") or config.get("unit") == "m":
        raise MissingSource(f"{version} lacks a verified conversion to storage")
    anchors = {}
    for y in range(year - 1, year + 2):
        for row in config["rows"]:
            m = row["month"]
            day = date(y, m, row.get("from_day", monthrange(y, m)[1]))
            if day in anchors or not 0 <= row["severe"] <= row["lower"] <= row["upper"]:
                raise ValueError(f"Bad curve on {day}")
            anchors[day] = row
    return sorted(anchors), anchors


def curve(day: date, version="shihmen_2022") -> dict:
    """Interpolate in calendar days. Shimen anchors at month ends.

    The policy experiment fixes the modern curve. Historical comparisons
    must explicitly request the version in force on the observation date.
    """
    days, anchors = _anchors(version, day.year)
    i = bisect_right(days, day)
    a, b = days[i - 1], days[i]
    weight = (day - a).days / (b - a).days
    return {k: anchors[a][k] + (anchors[b][k] - anchors[a][k]) * weight for k in NAMES}


def zone(storage: float, levels: dict, companion: float = 0.0) -> str:
    finite(storage, companion, *[levels[k] for k in NAMES])
    if storage < 0 or companion < 0:
        raise ValueError("Negative storage")
    if storage > levels["upper"]:
        return "above_upper"
    if storage + companion < levels["severe"]:
        return "below_severe"
    if storage + companion < levels["lower"]:
        return "lower_to_severe"
    return "upper_to_lower"


def capacity_for(day: date, by_year: dict[int | date, float]) -> float:
    key = day if day in by_year else day.year
    if key not in by_year or by_year[key] is None:
        raise MissingSource(f"Missing effective capacity for {day.year}")
    cap = by_year[key]
    finite(cap)
    if cap <= 0:
        raise ValueError("Non-positive capacity")
    return cap


@dataclass(frozen=True)
class Demand:
    public: float
    farm: float

    def __post_init__(self):
        finite(self.public, self.farm)
        if min(self.public, self.farm) < 0 or self.total <= 0:
            raise ValueError("Invalid planned demand")

    @property
    def total(self):
        return self.public + self.farm

    def limit(self, storage, levels):
        band = zone(storage, levels)
        if band == "below_severe":
            return self.public + self.farm * 0.5
        if band == "lower_to_severe":
            return self.public + self.farm * 0.75
        return None

    def baseline(self, storage, levels):
        ceiling = self.limit(storage, levels)
        if ceiling is not None:
            return ceiling
        return self.total + max(0, storage - levels["upper"]) / CASE["drain_days"]

    @classmethod
    def annual(cls, public, industry, agricultural, year):
        """Uniform monthly totals weighted by days, then uniform within month."""
        finite(public, industry, agricultural)
        if min(public, industry, agricultural) < 0:
            raise ValueError("Negative annual demand")
        days = 366 if isleap(year) else 365
        return cls((public + industry) / days, agricultural / days)
