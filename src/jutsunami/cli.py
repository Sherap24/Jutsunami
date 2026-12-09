"""Command-line entry point."""

import argparse
from dataclasses import replace
from pathlib import Path

from .app import run
from .vfx import VfxConfig


def main() -> int:
    parser = argparse.ArgumentParser(description="Real-time anime-inspired move recognition")
    parser.add_argument("--camera", type=int, default=0, help="OpenCV camera index (default: 0)")
    parser.add_argument("--width", type=int, default=None, help="requested capture width")
    parser.add_argument("--height", type=int, default=None, help="requested capture height")
    parser.add_argument("--fps", type=float, default=None, help="requested capture frame rate")
    parser.add_argument("--log", type=Path, default=Path("logs/events.jsonl"))
    parser.add_argument("--vfx", choices=("full", "low", "off", "legacy"), default="full",
                        help="effects quality; 'legacy' is the Phase 1 effect (default: full)")
    parser.add_argument("--clone-hold", type=float, default=None,
                        help="seconds the Shadow Clones stay fully visible (default: 10.0)")
    parser.add_argument("--frozen-clones", action="store_true",
                        help="clones keep the activation pose instead of copying your movement")
    parser.add_argument("--no-segmentation", action="store_true",
                        help="skip person segmentation (Shadow Clone shows a labeled fallback)")
    parser.add_argument("--profile", action="store_true",
                        help="print per-stage frame timings on exit")
    parser.add_argument("--record", nargs="?", const="", default=None, metavar="PATH",
                        help="record the window to an mp4 (default: recordings/); C toggles")
    args = parser.parse_args()
    legacy = args.vfx == "legacy"
    config = VfxConfig(quality="off" if legacy else args.vfx, segmentation=not args.no_segmentation,
                       clone_live=not args.frozen_clones)
    if args.clone_hold is not None:
        config = replace(config, clone_hold_s=args.clone_hold)
    return run(args.camera, args.log, config, legacy_effects=legacy, profile=args.profile,
               width=args.width, height=args.height, fps=args.fps,
               record=args.record is not None,
               record_path=Path(args.record) if args.record else None)


if __name__ == "__main__":
    raise SystemExit(main())
