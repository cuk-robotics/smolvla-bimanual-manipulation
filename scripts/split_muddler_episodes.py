"""Split continuous muddler recordings into separate insert and retrieve datasets using a CSV."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cuk_robotics.muddler_segments import build_segments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Finalized four-video recording folder")
    parser.add_argument("--cuts", type=Path, required=True, help="CSV with episode,cut_s[,retrieve_start_s]")
    parser.add_argument("--output", type=Path, required=True, help="New parent folder for insert and retrieve datasets")
    parser.add_argument("--repo-id", default="local/muddler_segments", help="Base ID for the two local LeRobot datasets")
    parser.add_argument("--time-reference", choices=("episode", "top-video"), default="episode",
                        help="Seconds since the episode start or since the source top_raw MP4 start")
    parser.add_argument("--validate-only", action="store_true", help="Print the cut plan without decoding or saving video")
    options = parser.parse_args()
    try:
        report = build_segments(options.source, options.cuts, options.output, options.repo_id, time_reference=options.time_reference,
                                validate_only=options.validate_only)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
