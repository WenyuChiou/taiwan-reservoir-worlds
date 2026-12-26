"""As-of inputs for the Shimen demonstration and the separately audited run."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from statistics import fmean, median

from pipeline.balance import finite
from pipeline.simulate.history import feedback, read_days
from pipeline.simulate.published import ANNOUNCEMENTS, calendar_data
from pipeline.simulate.rules import CASE, CURVES, Demand, MissingSource, ROOT, capacity_for, curve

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
    operator_weeks: tuple = field(default_factory=tuple)
    sources_by_day: dict = field(default_factory=dict)

    def cap(self, day):
        return capacity_for(day, self.capacity)

    def __post_init__(self):
        scale_check(self.scale)
        for d in (START, WEEK):
            finite(self.openings[d], self.cap(d))
            if not 0 <= self.openings[d] <= self.cap(d):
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
            "capacity": volume(self.cap(day)), "storage_now": volume(storage),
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


def text_hash(path):
    """Match Git text blobs across Windows and Unix. Binary source digests stay byte-for-byte."""
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def pinned(folder, evidence):
    """Verify a UTF-8 JSON receipt confined to the evidence package."""
    path = (folder / evidence["path"]).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file() or text_hash(path) != evidence["sha256"]:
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


def measured_inputs(scale=1.37):
    """Audited historical scenario for local tests. Ineligible for a shared ledger."""
    scale_check(scale)
    asof, results, choice = calendar_data()
    observations = check_series(START - 28 * ONE, END)
    demand, capacity, corrections, sources = {}, {}, {}, {}
    for day in observations:
        demand[day], capacity[day], corrections[day] = asof.values(day)
        py, cy = asof.sources(day)
        sources[day] = dict(plan=py, capacity=cy, adjustment=asof.prior(day))
    for year, start in ((2020, START), (2021, date(2021, 1, 1))):
        py, cy = asof.sources(start)
        check_availability(year, {
            "capacity_available_on": str(asof.issues[cy].capacity),
            "plan_available_on": str(asof.issues[py].operations),
            "start_available_on": str(asof.issues[year - 1].operations),
        })
    # A separate lookup for retrospective comparison. A snapshot may take only
    # releases through yesterday, and only when asked to guess human decisions.
    operators = {}
    for y in (2020, 2021):
        for row in results[y].history:
            operators[row.observation.day] = dict(release=row.observation.candidate_release,
                                                  storage=float(row.closing))
    starts = {d: asof.origin(d) for d in (START, WEEK)}
    origin = file_hash(ROOT / "data/annual/weeks.json") + file_hash(ANNOUNCEMENTS)
    return Inputs(True, scale, observations, starts, capacity, demand, corrections, operators,
                  sha256(origin.encode()).hexdigest(), tuple(choice["weeks"]), sources)


def earlier_week(day, scale):
    """Early reports lack dated plans and stocks. Include only observed prior weeks."""
    first = day - 28 * ONE
    past = check_series(first, day - ONE)
    inflow, rain = feedback(first, day - ONE, past)
    release = [o.candidate_release for o in past.values()]
    if any(v is None or v < 0 for v in release):
        raise MissingSource("Missing earlier weekly releases")
    scale_check(scale)

    def weekly(values):
        return [round(scale * fmean(values[i:i+7]), 3) for i in range(0, 28, 7)]

    month = ("early " if day.day <= 10 else "middle of " if day.day <= 20 else "late ")
    return dict(period_days=7, month=month + MONTHS[day.month - 1],
                release_per_day_last_4_weeks=weekly(release),
                inflow_per_day_last_4_weeks=weekly(inflow),
                rain_mm_last_4_weeks=[round(fsum(rain[i:i+7]), 2) for i in range(0, 28, 7)])


def verify_readings(a, b):
    reference = CURVES["shihmen_2022"]["rows"]
    if len(reference) != 12 or b.get("answer", {}).get("unclear_cells") != []:
        raise MissingSource("Incomplete rule check")
    for key, heading in (("upper", "上限"), ("lower", "下限"), ("severe", "嚴重下限")):
        values = [m[key] for m in reference]
        if a.get(key) != values or b["answer"].get(heading + "有效蓄水量") != values:
            raise MissingSource("Rule readings disagree")


def audited_inputs(manifest, multiplier):
    """Private evidence refers to the published frozen data. Never require raw archives on a second PC."""
    manifest = Path(manifest)
    if not manifest.is_file() or not Path(multiplier).is_file():
        raise MissingSource("The verified annual package or volume multiplier is missing")
    pkg = json.loads(manifest.read_text("utf-8"))
    if pkg.get("sample") is not False or pkg.get("version") != "shimen-annual-2":
        raise MissingSource("No approved annual data package")
    if text_hash(multiplier) != pkg["multiplier_sha256"]:
        raise MissingSource("Multiplier changed")
    scale = scale_check(json.loads(Path(multiplier).read_text("utf-8"))["factor"])

    def load(name):
        item = pkg["evidence"][name]
        return json.loads(pinned(manifest.parent, item).read_text("utf-8"))

    verify_readings(load("reading_a"), load("reading_b"))
    hits, receipt = load("comparison"), load("intake")
    for key in ("32726", "32727", "32728"):
        sha = receipt["hashes"].get(key + ".csv", "")
        if len(sha) != 64 or hits[key]["matched_rows"] != 1 or not hits[key]["matched_columns"]:
            raise MissingSource("Unverified annual cross-check")
        for _, _, offset in hits[key]["matched_columns"]:
            error = float(offset)
            finite(error)
            if not 0 <= error <= 0.05:
                raise MissingSource("Annual precision mismatch")
    check = load("checks")
    if not all(check.get(str(i)) == "pass" for i in (1, 2, 3, 17, 20, 21, 22, 23, 24, 28, 29, 30, 39, 40)):
        raise MissingSource("Mandatory checks have not passed")
    base = measured_inputs(scale)
    if (check.get("mock_complete") is not True or check.get("data_sha256") != base.source_hash
            or load("weeks") != json.loads((ROOT / "data/annual/weeks.json").read_text("utf-8"))):
        raise MissingSource("Offline proof does not cover these dates and inputs")
    return replace(base, sample=False, source_hash=text_hash(manifest))
