"""As-of inputs for the Shimen demonstration and the separately audited run."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from statistics import fmean, median

from pipeline.balance import finite
from pipeline.simulate.history import feedback, prior_adjustment, read_days, reconcile
from pipeline.simulate.rules import CASE, CURVES, Demand, MissingSource, ROOT, curve

START = date(2020, 9, 1)
WEEK = date(2021, 5, 25)
END = date(2021, 7, 5)
ONE = timedelta(days=1)
MONTHS = "January February March April May June July August September October November December".split()


def scale_check(factor):
    finite(factor)
    if not .6 <= factor <= 1.6 or .9 <= factor <= 1.1:
        raise ValueError("Volume multiplier is missing or too close to one")
    return factor


def check_series(first, last):
    obs = {r.day: r for r in read_days(first, last)}
    for day, row in obs.items():
        if row.inflow is None or row.rain_mm is None:
            raise MissingSource(f"Missing inflow or rain on {day}")
        finite(row.inflow, row.rain_mm)
        if min(row.inflow, row.rain_mm) < 0:
            raise MissingSource(f"Negative observation on {day}")
    return obs


@dataclass(frozen=True)
class Inputs:
    sample: bool
    scale: float
    observations: dict
    openings: dict
    capacity: dict
    plan: dict
    corrections: dict
    operators: dict | None
    source_hash: str

    def __post_init__(self):
        scale_check(self.scale)
        for d in (START, WEEK):
            finite(self.openings[d], self.capacity[d.year])
            if not 0 <= self.openings[d] <= self.capacity[d.year]:
                raise ValueError("Opening balance outside capacity")

    def snapshot(self, day, days, storage, *, people=False):
        """An allowlist. No daily release, observed storage or downstream inflow in run mode."""
        finite(storage)
        if storage < 0 or days not in (7, 14, 28, 42):
            raise ValueError("Invalid period")
        flow, wet = feedback(day - 28 * ONE, day - ONE, self.observations)

        def volume(number):
            return round(number * self.scale, 3)

        def weeks(series):
            return [volume(fmean(series[i:i + 7])) for i in range(0, 28, 7)]

        month = ("early " if day.day <= 10 else "middle of " if day.day <= 20 else "late ")
        state = {
            "days": days, "month": month + MONTHS[day.month - 1],
            "capacity": volume(self.capacity[day.year]), "storage_now": volume(storage),
            "planned_demand_per_day": {k: volume(v) for k, v in asdict(self.plan[day]).items()},
            "inflow_per_day_last_4_weeks": weeks(flow),
            "rain_mm_last_4_weeks": [round(fsum(wet[i:i + 7]), 2) for i in range(0, 28, 7)],
            "expected_inflow_per_day": volume(median(flow[-7:])),
        }
        if people and self.operators is not None:
            state["release_per_day_last_4_weeks"] = weeks(
                [self.operators[day - n * ONE]["release"] for n in range(28, 0, -1)])
        return state, {k: volume(v) for k, v in curve(day).items()}

    def volume(self, masked):
        return masked / self.scale


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def example_inputs():
    """Real dry-season inflow and rain. All other inputs are illustrative."""
    demo = CASE["example"]
    observations = check_series(START - 28 * ONE, END)
    trigger = file_hash(ROOT / "config/reservoirs.json")
    for year in (2020, 2021):
        trigger += file_hash(ROOT / f"data/history/shimen-{year}-daily.csv")
    return Inputs(True, 1.37, observations, {START: demo["start"], WEEK: demo["week_start"]},
                  {int(k): v for k, v in demo["capacity"].items()},
                  {day: Demand(**demo["demand"]) for day in observations},
                  {day: demo["daily_adjustment"] for day in observations},
                  None, sha256(trigger.encode()).hexdigest())


def pinned(folder, evidence):
    """Resolve an existing file inside the evidence package and verify its bytes."""
    path = (folder / evidence["path"]).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file() or file_hash(path) != evidence["sha256"]:
        raise MissingSource("Missing or changed evidence file")
    return path


def check_availability(year, row):
    """Require evidence that each input was known before its first decision."""
    if year not in (2020, 2021):
        return
    first = START if year == 2020 else date(2021, 1, 1)
    for key, cutoff in (("capacity_available_on", first), ("plan_available_on", first),
                        ("start_available_on", START if year == 2020 else WEEK)):
        try:
            published = date.fromisoformat(row[key])
        except (KeyError, TypeError, ValueError) as exc:
            raise MissingSource(f"Invalid availability date for {year} {key}") from exc
        if published >= cutoff:
            raise MissingSource(f"{year} {key} was unavailable before {cutoff}")


def audited_inputs(manifest, multiplier):
    """Require frozen, independently reconciled inputs. Never fill a gap with the demo."""
    manifest = Path(manifest)
    if not manifest.is_file() or not Path(multiplier).is_file():
        raise MissingSource("The verified annual package or volume multiplier is missing")
    package = json.loads(manifest.read_text("utf-8"))
    if package.get("sample") is not False or package.get("version") != "shimen-annual-1":
        raise MissingSource("No approved annual data package")
    folder = manifest.parent
    for key in ("32726", "32727", "32728", "reading_a", "reading_b", "checks"):
        pinned(folder, package["evidence"][key])
    if package["evidence"]["reading_a"]["sha256"] == package["evidence"]["reading_b"]["sha256"]:
        raise MissingSource("Two independent readings are needed")
    expected = CURVES["shihmen_2022"]["rows"]
    for key in ("reading_a", "reading_b"):
        if package[key] != expected:
            raise MissingSource("Rule readings disagree")
    proof = json.loads(pinned(folder, package["evidence"]["checks"]).read_text("utf-8"))
    if not all(proof.get(str(test)) == "pass" for test in (1, 2, 3, 17, 20, 21, 22, 23, 24, 28, 29, 30, 39)):
        raise MissingSource("Mandatory checks have not passed")
    if not proof.get("mock_complete") or proof.get("data_sha256") != file_hash(pinned(folder, package["annual"])):
        raise MissingSource("Offline proof does not cover these inputs")
    scale = scale_check(json.loads(Path(multiplier).read_text("utf-8"))["factor"])
    if file_hash(multiplier) != package["multiplier_sha256"]:
        raise MissingSource("Multiplier changed")
    rows = json.loads(pinned(folder, package["annual"]).read_text("utf-8"))
    capacity, operators, audits, plans = {}, {}, [], {}
    previous = None
    for year in range(2018, 2022):
        if file_hash(ROOT / f"data/history/shimen-{year}-daily.csv") != package["daily"][str(year)]:
            raise MissingSource("Daily series changed")
        a = rows[str(year)]
        check_availability(year, a)
        series = list(read_days(date(year, 1, 1), date(year, 12, 31)))
        if any(o.candidate_release is None for o in series):
            raise MissingSource(f"Incomplete release record for {year}")
        annual = fsum(o.candidate_release for o in series)
        # Comparison at the recorded precision, in ten thousand cubic metres.
        finite(a["release"], a["resolution"])
        if not 0 < a["resolution"] <= 1 or abs(annual - a["release"]) > a["resolution"] / 2:
            raise MissingSource(f"Unconfirmed release composition for {year}")
        if previous is not None and abs(a["start"] - previous) >= .01:
            raise MissingSource("Annual balances do not join")
        if a.get("end") is None:
            raise MissingSource(f"Missing year-end storage for {year}")
        previous = a["end"]
        capacity[year] = a["capacity"]
        report, replay = reconcile(year, a["start"], a["end"], a["capacity"], series,
                                   definition_checked=True, published_on=date.fromisoformat(a["published_on"]))
        if not report.usable:
            raise MissingSource(f"Annual storage mismatch for {year}")
        audits.append(report)
        for obs, result in zip(series, replay, strict=True):
            operators[obs.day] = dict(release=obs.candidate_release, storage=result.end)
        plans[year] = (date.fromisoformat(a["plan_available_on"]),
                       Demand.annual(a["public"], a["industry"], a["agriculture"], year))
    observations = check_series(START - 28 * ONE, END)
    demand, adjustments = {}, {}
    for day in observations:
        if day < START:
            continue
        available, demand[day] = plans[day.year]
        if available >= day:
            raise MissingSource("Demand estimate uses a later publication")
        adjustments[day] = prior_adjustment(day, audits)
    # A retrospective curve may close with the year's residual. Each scenario starts
    # from an as-of reconstruction, using prior-year corrections even in the lead-in.
    openings = {}
    for day in (START, WEEK):
        before = [o for o in read_days(date(day.year, 1, 1), day - ONE)]
        openings[day] = rows[str(day.year)]["start"] + fsum(
            o.inflow - o.candidate_release + prior_adjustment(o.day, audits) for o in before)
    return Inputs(False, scale, observations, openings, capacity, demand, adjustments,
                  operators, file_hash(manifest))
