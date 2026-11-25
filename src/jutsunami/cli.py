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
                        help="effects quality; 'legacy' restores the Phase 1 effect (default: full)")
    parser.add_argument("--clone-hold", type=float, default=None,
                        help="seconds the Shadow Clones stay fully visible (default: 4.0)")
    parser.add_argument("--no-segmentation", action="store_true",
                        help="skip person segmentation (Shadow Clone shows a labeled fallback)")
    parser.add_argument("--profile", action="store_true",
                        help="print per-stage frame timings on exit")
    args = parser.parse_args()
    legacy = args.vfx == "legacy"
    config = VfxConfig(quality="off" if legacy else args.vfx, segmentation=not args.no_segmentation)
    if args.clone_hold is not None:
        config = replace(config, clone_hold_s=args.clone_hold)
    return run(args.camera, args.log, config, legacy_effects=legacy, profile=args.profile,
               width=args.width, height=args.height, fps=args.fps)


if __name__ == "__main__":
    raise SystemExit(main())
