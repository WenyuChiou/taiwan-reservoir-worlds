"""Play the offline demo or explicitly run a separate decision experiment."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import webbrowser

ROOT = Path(__file__).resolve().parent


def setup():
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11 or later is required")
    import sqlite3
    from pipeline.period import YEARS
    from pipeline.llm.rounds import people

    provenance = ROOT / "data/PROVENANCE.csv"
    required = {f"data/history/shimen-{year}-{interval}.csv" for year in YEARS
                for interval in ("daily", "monthly")}
    required.update(("data/annual/shimen.csv", "data/annual/sources.csv", "data/annual/weeks.json",
                     "data/annual/checkpoints.csv", "data/context/shimen-events.json",
                     "data/context/shimen-stock.csv", "data/annual/demand.csv"))
    verified = set()
    with provenance.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["path"] not in required:
                continue
            path = (ROOT / row["path"]).resolve()
            if not path.is_relative_to(ROOT / "data") or sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise SystemExit("A history file changed. See data/PROVENANCE.csv")
            verified.add(row["path"])
    if verified != required:
        raise SystemExit("Incomplete Shimen data")
    print(f"Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}, "
          f"{len(verified)} data files, {len(people.minds())} minds. No packages to install.")


def demo(show=True):
    from pipeline.llm.example import fake_round
    from pipeline.llm.inputs import measured_inputs
    from pipeline.llm.rounds import api
    from scripts.ai_round import execute
    from scripts.build_site import build

    # Only demo inputs get a versioned example cache. Production has one fixed ledger.
    config = sha256()
    for pattern in ("config/*.json", "starter/*.py", "prompts/*.txt", "schemas/*.json", "minds/*.json",
                    "pipeline/**/*.py", "scripts/ai_round.py", "data/history/shimen-*-daily.csv",
                    "data/annual/*.csv", "data/annual/weeks.json"):
        for path in sorted(ROOT.glob(pattern)):
            if not path.name.startswith("test_"):
                config.update(path.relative_to(ROOT).as_posix().encode())
                config.update(sha256(path.read_bytes()).digest())
    folder = ROOT / "data/ai/examples" / config.hexdigest()[:16]
    print("Using historical water data with offline sample answers. No model will be called.", flush=True)
    execute(measured_inputs(), api.Ledger(folder / "questions"), folder, fixture=fake_round, verbose=False)
    target = build(folder / "site", ROOT / "web/dist")
    if show and not os.environ.get("CI"):
        webbrowser.open(target.as_uri(), new=2)
    return target


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmd = cli.add_subparsers(dest="command", required=True)
    cmd.add_parser("setup", help="check the standard library, minds and input hashes")
    cmd.add_parser("demo", help="build and open the offline example").add_argument("--no-open", action="store_true")
    cmd.add_parser("test", help="run both offline suites")
    for kind in ("reservoir", "mind"):
        check = cmd.add_parser("check-" + kind, help=f"validate a proposed {kind} offline")
        check.add_argument("path", type=Path)
    trial = cmd.add_parser("decide", help="compare prompts on a fictional week",
                           description="Without --offline this uses your configured Cloudflare account "
                                       "and sends up to three requests.")
    trial.add_argument("--decisions", type=int, required=True, choices=(1, 2, 3))
    trial.add_argument("--offline", action="store_true", help="use the built-in local test response")
    args = cli.parse_args()
    if args.command == "setup":
        setup()
    elif args.command == "demo":
        demo(not args.no_open)
    elif args.command == "decide":
        from pipeline.providers.trial import compare
        compare(ROOT, args.decisions, args.offline)
    elif args.command in ("check-reservoir", "check-mind"):
        from pipeline.contribute import check_mind, check_reservoir
        try:
            if args.command == "check-reservoir":
                result = check_reservoir(args.path)
                end, spill = (str(result[k]).removesuffix(".0") for k in ("end", "spill"))
                print(f"OK {result['id']} / {result['days']} days / end {end} / overflow {spill} (10000 m3)")
                print("Opening storage by band:", result["bands"])
            else:
                proposal = check_mind(args.path)
                print(f"OK {proposal['id']} / proposal only. Check the source and wording by hand.")
        except (OSError, csv.Error, ValueError, OverflowError, RecursionError) as error:
            cli.error(str(error))
    elif args.command == "test":
        for group in ("starter", "tests"):
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", group, "-v"],
                           cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
