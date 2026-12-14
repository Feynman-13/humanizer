"""CLI for the writing-replay forger: ``python -m humanizer.replay``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .. import __version__
from . import driver, planner, script as script_mod
from .obsctl import ObsController


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="humanizer-replay",
        description="Forge a human writing replay in Word: simulated thinking, timed pauses, realistic keystrokes.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "workflow:\n"
            "  1. humanizer-replay essay.txt --dry-run --thoughts   # review the plan\n"
            "  2. humanizer-replay essay.txt -o plan.json --seed 7  # compile a script\n"
            "  3. focus Word, then: humanizer-replay --from-script plan.json --obs\n"
        ),
    )
    parser.add_argument("input", nargs="?", help="text file (default: stdin)")
    parser.add_argument("-o", "--output", metavar="JSON", help="save the compiled script")
    parser.add_argument(
        "--from-script", metavar="JSON",
        help="execute a previously compiled script instead of planning again",
    )
    parser.add_argument("--seed", type=int, help="seed for reproducible timing")
    parser.add_argument(
        "--speed", type=float, default=None,
        help="speed multiplier; >1 is faster (default: 1.0; rescales --from-script)",
    )
    parser.add_argument(
        "--llm", action="store_true",
        help="use an OpenAI-compatible model to analyse the thinking process",
    )
    parser.add_argument("--model", help="model name for --llm")
    parser.add_argument("--base-url", help="base URL for --llm")
    parser.add_argument(
        "--thoughts", action="store_true", help="print the simulated thinking process"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the timeline without typing"
    )
    parser.add_argument(
        "--obs", action="store_true", help="start/stop OBS recording with the replay"
    )
    parser.add_argument("--obs-url", help="OBS WebSocket URL (default: ws://localhost:4455)")
    parser.add_argument("--obs-password", help="OBS WebSocket password (or OBS_WS_PASSWORD)")
    parser.add_argument(
        "--focus-title", help="window title substring to focus before typing (e.g. Word)"
    )
    parser.add_argument(
        "--countdown", type=float, default=3.0,
        help="seconds to wait before typing (default: 3)",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="suppress the summary")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _force_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):  # pragma: no cover - redirected stream
            pass


def _print_thoughts(plan) -> None:
    for i, thought in enumerate(plan.thoughts, 1):
        flag = " [corrects]" if thought.revise else ""
        print(
            f"{i:>3}. [{thought.boundary}] hesitate={thought.hesitation:.2f}{flag}\n"
            f"      think: {thought.intent}\n"
            f"      write: {thought.span[:70]!r}",
            file=sys.stderr,
        )


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _force_utf8()
    if args.speed is not None and args.speed <= 0:
        print("error: --speed must be greater than zero", file=sys.stderr)
        return 2
    speed = args.speed if args.speed is not None else 1.0

    try:
        if args.from_script:
            replay = script_mod.load_script(args.from_script)
            if args.speed is not None and abs(replay.speed - speed) > 1e-6:
                replay = script_mod.respeed_script(replay, speed)
            if args.obs:
                replay = script_mod.with_record_controls(replay)
        else:
            text = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
            if not text.strip():
                print("error: no input text", file=sys.stderr)
                return 2
            plan = planner.plan_thinking(
                text,
                use_llm=args.llm,
                seed=args.seed,
                model=args.model,
                base_url=args.base_url,
            )
            replay = script_mod.compile_script(
                text, plan, seed=args.seed, speed=speed, with_obs=args.obs
            )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.thoughts:
        _print_thoughts(replay.plan)

    if args.output:
        script_mod.save_script(replay, args.output)

    if args.dry_run:
        sys.stdout.write(driver.format_timeline(replay) + "\n")
        return 0

    needs_clipboard = any(
        len(stroke.key) == 1 and ord(stroke.key) >= 128
        for action in replay.actions
        for stroke in action.strokes
    )
    if needs_clipboard:
        try:
            import pyperclip  # noqa: F401  # preflight before any OBS/key action
        except ImportError:
            print(
                "error: non-ASCII text needs pyperclip; pip install pyperclip",
                file=sys.stderr,
            )
            return 2

    obs: ObsController | None = None
    if args.obs:
        try:
            obs = ObsController(url=args.obs_url, password=args.obs_password)
            obs.connect()
        except (RuntimeError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    try:
        driver.execute(
            replay,
            focus_title=args.focus_title,
            countdown=args.countdown,
            dry_run=False,
            obs=obs,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        if obs is not None:
            obs.close()

    if not args.quiet:
        print(
            f"replay complete: {replay.keystrokes} keystrokes, "
            f"{replay.total_ms / 1000:.1f} s, plan={replay.plan.source}",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
