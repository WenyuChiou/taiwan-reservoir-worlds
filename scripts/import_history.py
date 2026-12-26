"""Rebuild records from a folder containing original, dated exports."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.ingest.shimen import build  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder with source files and .meta receipts")
    parser.add_argument("--output", type=Path, required=True, help="New output folder")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new folder to avoid overwriting a snapshot")
    build(args.folder, args.output)
