"""Compile one self-contained replay. No CDN, API or browser storage."""
import argparse
from datetime import date, timedelta
from math import fsum, isclose
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.llm.site import PATHS, review
from pipeline.llm.rounds import people
from pipeline.simulate.history import read_days
from pipeline.simulate.rules import CURVES
from scripts.history_data import strip
from scripts.share import metadata, publish_files

WEB = ROOT / "web"
JS = ("world/relief", "world/scene", "world/flat", "world/stage", "state", "graphs", "pages/choose",
      "pages/counter", "pages/minds", "pages/home", "pages/drought", "pages/four", "pages/history", "pages/log", "pages/reading", "pages/tour",
      "picture", "status", "main")
CSS = ("common", "game", "counter", "story", "replay", "history", "log", "reading", "tour", "status")


def read(path):
    return path.read_text(encoding="utf-8")


def encode(data):
    """The HTML parser sees no end tag, even in a quoted model answer."""
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            .replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e"))


def context(policy, week, production):
    """Keep observation dates and the two independent simulation origins explicit."""
    mapping = {}
    season = []
    first = date(2020, 9, 1)
    for row in read_days(first, date(2021, 7, 5)):
        mapping[row.day.isoformat()] = (row.inflow, row.rain_mm)
        season.append([row.day.isoformat(), row.inflow, row.rain_mm])
    days = list(mapping)
    if len(days) != 308 or [d["date"] for d in policy["baselines"]["rule"]] != days:
        raise ValueError("The drought calendar and rule replay differ")
    if [d["date"] for d in policy["baselines"]["full"]] != days or len(policy["levels"]) != len(days):
        raise ValueError("Incomplete baseline")
    playable = [str(date(2021, 5, 25) + timedelta(days=i)) for i in range(7)]
    for i, key in enumerate(playable):
        if mapping[key] != (week["inflows"][i], week["rain"][i]):
            raise ValueError(f"Replay observations disagree on {key}")
    if any(len(policy[k]) != len(days) for k in ("demand", "capacity")):
        raise ValueError("Incomplete capacity or demand series")
    for name in ("rule", "full"):
        base = policy["baselines"][name]
        for i, row in enumerate(base):
            cap, demand = policy["capacity"][i], policy["demand"][i]
            total = fsum((row["start"], season[i][1], row["adjustment"], row["underflow"]))
            out = fsum(row[k] for k in ("applied", "end", "spill"))
            if (cap <= 0 or demand < 0 or not 0 <= row["end"] <= cap
                    or not isclose(total, out, abs_tol=1e-6)
                    or not isclose(row["shortage"], max(demand - row["applied"], 0), abs_tol=1e-6)
                    or i and row["start"] != base[i - 1]["end"]):
                raise ValueError(f"Broken baseline: {name} on {days[i]}")
    for page, dates in ((policy, days), (week, playable)):
        if set(page["arms"]) != {"none", "reference", "must", "gate"}:
            raise ValueError("The four independent branches are required")
        for name, arm in page["arms"].items():
            line = arm["days"]
            if (len(line) > len(dates) or (len(line) != len(dates) and not arm["stopped"])
                    or [r["date"] for r in line] != dates[:len(line)]):
                raise ValueError(f"Missing dates in {name} without a stop record")
            if arm["stopped"] and (len(line) == len(dates) or arm["stopped"] != dates[len(line)]):
                raise ValueError(f"Stop date mismatch in {name}")
            for i, item in enumerate(line):
                if page is policy and (item["capacity"] != policy["capacity"][i]
                                       or item["demand"] != policy["demand"][i]):
                    raise ValueError(f"Inconsistent capacity or plan in {name}")
                if mapping[item["date"]] != (item["inflow"], item["rain"]):
                    raise ValueError(f"Wrong observation in {name}")
                total = fsum(item[k] for k in ("start", "inflow", "adjustment", "underflow"))
                out = fsum(item[k] for k in ("applied", "end", "spill"))
                if (not isclose(total, out, abs_tol=1e-6) or item["capacity"] <= 0
                        or i and not isclose(item["start"], line[i-1]["end"], abs_tol=1e-6)):
                    raise ValueError(f"Broken daily balance in {name}")
    if production and CURVES.get("verified") is not True:
        raise ValueError("The local rule table has not been verified")
    return dict(season=season, curve=CURVES["shihmen_2022"]["rows"], strip=strip())


def check_week_slots(batch):
    """Accept a previous export's two empty slots without hiding any decision."""
    rows = batch.get("earlier_weeks", [])
    empty = [dict(year=y, date=None, status="unavailable",
                  reason=["uncertain_early_curve"]) for y in (2002, 2004)]
    if not isinstance(rows, list):
        raise ValueError("Invalid historical comparisons")
    if len(rows) == 3 and rows[:2] == empty:
        rows = rows[2:]
        batch["earlier_weeks"] = rows
    if rows and (len(rows) != 1 or not isinstance(rows[0], dict)
                 or rows[0].get("year") != 2015 or rows[0].get("date") != "2015-03-23"):
        raise ValueError("Unexpected historical comparison")


def replay(folder, production=False, *, preview=False):
    if preview and production:
        raise ValueError("Production and local preview are mutually exclusive")
    folder = Path(folder)
    docs = {key: json.loads(read(folder / key)) for key in PATHS}
    check_week_slots(docs["people/2021-05-25.json"])
    review(docs, production=production, preview=preview)
    mode = docs["index.json"]["sample"]
    if type(mode) is not bool or any(row.get("sample") is not mode for row in docs.values()):
        raise ValueError("The five replay documents must use the same provider mode")
    if not mode and not (production or preview):
        raise ValueError("Real decisions require the full production checks")
    batch = docs["people/2021-05-25.json"]
    minds = people.minds()
    if batch.get("questions") != people.GAME["questions"] or batch.get("minds") != minds:
        raise ValueError("Saved quiz or mind definitions differ from this checkout")
    expected = {"people", *(f"you{i:03b}" for i in range(8)), *("mind_" + m["id"] for m in minds)}
    if set(batch["items"]) != expected:
        raise ValueError("Missing question, mind or guess")
    for m in minds:
        if any(not s["url"].startswith("https://") for s in m["sources"]):
            raise ValueError("Only HTTPS literature links are supported")
    if not mode:
        from scripts.replay_checks import validate_recording
        validate_recording(docs)
    history = context(docs["policy/drought_2020_21.json"], docs["choose/2021-05-25.json"], production)
    return {"info": docs["index.json"], "history": history, "week": docs["choose/2021-05-25.json"],
            "people": batch, "minds": minds, "game": people.GAME,
            "policy": docs["policy/drought_2020_21.json"], "reservoirs": docs["reservoirs.json"]}


def program(sample):
    names = (*JS[:-1], "pages/system", JS[-1]) if sample else JS
    return "\n".join(read(WEB / "src" / f"{name}.js") for name in names)


def build(folder, output, production=False, *, preview=False, base="", cards=WEB / "previews"):
    data = replay(folder, production, preview=preview)
    terrain = {name: json.loads(read(WEB / "terrain" / f"{name}.json"))
               for name in ("taiwan", "shihmen", "coast")}
    styles = "\n".join(read(WEB / "src" / f"{name}.css") for name in CSS)
    code = program(data["info"]["sample"])
    pages = metadata(data["info"]["sample"], Path(cards), base)
    html = (read(WEB / "template.html").replace("<!-- LINKS -->", encode(pages)).replace("/* STYLES */", styles)
            .replace("/* PROGRAM */", code).replace("<!-- TERRAIN -->", encode(terrain))
            .replace("<!-- REPLAY -->", encode(data)))
    target = publish_files(Path(output), html, pages, Path(cards))
    print(f"{target} ({len(gzip.compress(target.read_bytes())):,} gzip bytes, "
          f"{len(pages)} entries, sample={data['info']['sample']})")
    return target


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--records", type=Path, default=ROOT / "data/ai/demo/site")
    opts.add_argument("--out", type=Path, default=WEB / "dist")
    mode = opts.add_mutually_exclusive_group()
    mode.add_argument("--production", action="store_true")
    mode.add_argument("--preview", action="store_true",
                      help="local review of recorded decisions, retaining the rule-table warning")
    opts.add_argument("--base-url", default="", help="HTTPS root for absolute social image URLs")
    opts.add_argument("--cards", type=Path, default=WEB / "previews", help="rendered preview directory")
    cfg = opts.parse_args()
    build(cfg.records, cfg.out, cfg.production, preview=cfg.preview, base=cfg.base_url, cards=cfg.cards)


if __name__ == "__main__":
    main()
