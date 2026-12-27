"""Verify the stored dates or save a complete offline audit in a new directory."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.simulate.calendar_audit import inspect, verified  # noqa: E402
from pipeline.simulate.effective import review  # noqa: E402


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output", type=Path, help="New folder for reports, never overwritten")
    args.add_argument("--candidate", action="store_true", help="Calculate before comparing to stored choices")
    cfg = args.parse_args()
    results, inputs, selected = inspect() if cfg.candidate else verified()
    reports = [row.report for row in results.values()]
    dated = review(results)
    counts = {}
    for key in dated["band"]["bounds"]:
        year = int(key[:4])
        counts[year] = counts.get(year, 0) + 1
    print("year observed_days scalar_days interval_days scalar_status")
    for row in reports:
        print(row["year"], row["days"], row["supported_days"], counts.get(row["year"], 0),
              ("full" if row["full"] else "partial") if row["ok"] else ",".join(row["failures"]))
    print(json.dumps(selected["weeks"], ensure_ascii=False))
    if cfg.output:
        cfg.output.mkdir(parents=True, exist_ok=False)
        for name, data in (("weeks", selected), ("inputs", inputs), ("years", reports),
                           ("effective", dated)):
            (cfg.output / (name + ".json")).write_text(
                json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
