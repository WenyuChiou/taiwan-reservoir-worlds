"""Reproduce the published Shimen extract from the local WRA operations and capacity workbooks."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.ingest.annual import collect, save_annual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    reports = ROOT / "data/annual/sources.csv"
    rows = collect(args.folder, reports)
    args.output.mkdir(parents=True, exist_ok=False)
    save_annual(rows, args.output / "shimen.csv")
    print(f"{len(rows)} years; only the Shimen row has been extracted.")


if __name__ == "__main__":
    main()
