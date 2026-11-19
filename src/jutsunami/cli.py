"""Command-line entry point."""

import argparse
from pathlib import Path

from .app import run


def main() -> int:
    parser = argparse.ArgumentParser(description="Real-time anime-inspired move recognition")
    parser.add_argument("--camera", type=int, default=0, help="OpenCV camera index (default: 0)")
    parser.add_argument("--log", type=Path, default=Path("logs/events.jsonl"))
    args = parser.parse_args()
    return run(args.camera, args.log)


if __name__ == "__main__":
    raise SystemExit(main())

