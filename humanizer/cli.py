"""Command-line interface for ai-humanizer.

Reports go to stderr and rewritten text goes to stdout, so ``humanize in.txt |
less`` stays clean and ``humanize in.txt -o out.txt`` never mixes metadata into
the document.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Sequence

from . import __version__, llm
from .config import HumanizeConfig
from .detector import format_estimates, simulate_detectors
from .engine import HumanizeResult, humanize
from .metrics import measure, verdict


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser (kept separate for testability)."""
    parser = argparse.ArgumentParser(
        prog="humanize",
        description="Rewrite machine-sounding prose into natural human writing.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  humanize essay.txt -o essay_human.txt\n"
            "  cat draft.md | humanize --intensity 0.9 > clean.md\n"
            "  humanize --score essay.txt        # only show the risk estimate\n"
            "  humanize --budget 35 essay.txt     # iterate until risk <= 35\n"
            "  humanize --batch ./drafts --out-dir ./rewritten\n"
        ),
    )
    parser.add_argument("input", nargs="?", help="input file (default: stdin)")
    parser.add_argument("-o", "--output", help="output file (default: stdout)")
    parser.add_argument(
        "-i", "--intensity", type=float, default=0.72,
        help="rewrite strength, 0.0-1.0 (default: 0.72)",
    )
    parser.add_argument("--seed", type=int, help="seed for reproducible output")
    parser.add_argument(
        "--candidates", type=int, default=5,
        help="independent rewrites to try; keep the lowest-risk one (default: 5)",
    )
    parser.add_argument(
        "--target-burstiness", type=float, default=0.72,
        help="preferred sentence-length variance, 0.0-1.0",
    )
    parser.add_argument("--no-opinions", action="store_true")
    parser.add_argument("--no-colloquial", action="store_true")
    parser.add_argument("--no-rhythm", action="store_true")
    parser.add_argument("--no-punctuation", action="store_true")
    parser.add_argument(
        "--llm", action="store_true",
        help="use an OpenAI-compatible model for deep rewriting",
    )
    parser.add_argument("--model", help="model name for --llm")
    parser.add_argument("--base-url", help="base URL for --llm")
    parser.add_argument(
        "--score", action="store_true", help="only report metrics, do not rewrite"
    )
    parser.add_argument("--diff", action="store_true", help="show a unified diff")
    parser.add_argument("--json", action="store_true", help="JSON report on stderr")
    parser.add_argument(
        "--budget", type=float,
        help="re-apply transforms until risk drops to this value",
    )
    parser.add_argument(
        "--max-passes", type=int, default=3, help="cap for --budget (default: 3)"
    )
    parser.add_argument("--batch", metavar="DIR", help="rewrite every .txt/.md in DIR")
    parser.add_argument("--out-dir", metavar="DIR", help="destination for --batch")
    parser.add_argument("-q", "--quiet", action="store_true", help="suppress report")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _force_utf8() -> None:
    """Avoid cp936 errors when Windows stdout meets an em dash."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):  # pragma: no cover - redirected stream
            pass


def _read(path: str | None) -> str:
    return Path(path).read_text(encoding="utf-8") if path else sys.stdin.read()


def _write(text: str, path: str | None) -> None:
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")


def _config_from(args: argparse.Namespace) -> HumanizeConfig:
    return HumanizeConfig(
        intensity=args.intensity,
        colloquial=not args.no_colloquial,
        opinions=not args.no_opinions,
        rhythm=not args.no_rhythm,
        punctuation=not args.no_punctuation,
        target_burstiness=args.target_burstiness,
        seed=args.seed,
        candidates=args.candidates,
    )


def _rewrite(
    text: str, config: HumanizeConfig, args: argparse.Namespace
) -> tuple[HumanizeResult, int]:
    """Run one or more passes, optionally stopping at a risk budget."""
    started = time.perf_counter()
    if args.llm:
        rewritten = llm.llm_rewrite(
            text, config, model=args.model, base_url=args.base_url
        )
        result = HumanizeResult(
            text=rewritten,
            original=measure(text),
            rewritten=measure(rewritten),
            applied={"llm": 1},
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return result, 1

    result = humanize(text, config)
    passes = 1
    budget = args.budget
    cap = max(1, args.max_passes)
    while budget is not None and result.rewritten.risk > budget and passes < cap:
        # Later passes work on already-edited prose. Keep the same voice,
        # lower the intensity and search less: otherwise stance markers pile
        # up and the text drifts into parody while the score keeps improving.
        softer = replace(
            config,
            intensity=max(0.15, config.intensity * (0.6 ** passes)),
            opinions=False,
            candidates=max(1, config.candidates // 2),
        )
        nxt = humanize(result.text, softer)
        if nxt.rewritten.risk >= result.rewritten.risk:  # no further gain
            break
        merged = {k: result.applied.get(k, 0) + nxt.applied.get(k, 0)
                  for k in set(result.applied) | set(nxt.applied)}
        result = replace(
            nxt,
            original=result.original,
            applied=merged,
            elapsed_ms=round(result.elapsed_ms + nxt.elapsed_ms, 2),
        )
        passes += 1
    return result, passes


def _report_json(result: HumanizeResult, passes: int) -> str:
    payload = {
        "passes": passes,
        "before": result.original.as_dict(),
        "after": result.rewritten.as_dict(),
        "risk_drop": result.risk_drop,
        "edits": result.applied,
        "detectors": [d.__dict__ for d in simulate_detectors(result.text)],
        "elapsed_ms": result.elapsed_ms,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _report_text(result: HumanizeResult, passes: int) -> str:
    before, after = result.original, result.rewritten
    edits = ", ".join(f"{k}={v}" for k, v in sorted(result.applied.items())) or "none"
    lines = [
        f"passes       : {passes}",
        f"size         : {before.word_count} words / {before.sentence_count} sentences",
        f"risk         : {before.risk:.1f} -> {after.risk:.1f}  ({result.risk_drop:+.1f})  [{verdict(before.risk)} -> {verdict(after.risk)}]",
        f"perplexity   : {before.perplexity_proxy:.3f} -> {after.perplexity_proxy:.3f}",
        f"burstiness   : {before.burstiness:.3f} -> {after.burstiness:.3f}",
        f"edits        : {edits}",
        "detectors (simulated, after):",
        format_estimates(simulate_detectors(result.text)),
        f"elapsed      : {result.elapsed_ms:.2f} ms",
    ]
    return "\n".join(lines) + "\n"


def _batch(args: argparse.Namespace, config: HumanizeConfig) -> int:
    """Rewrite all text files in a directory into a parallel output tree."""
    source = Path(args.batch)
    if not source.is_dir():
        print(f"error: not a directory: {source}", file=sys.stderr)
        return 2
    destination = Path(args.out_dir) if args.out_dir else source / "humanized"
    destination.mkdir(parents=True, exist_ok=True)

    files = sorted([*source.glob("*.txt"), *source.glob("*.md")])
    for path in files:
        result, _ = _rewrite(path.read_text(encoding="utf-8"), config, args)
        (destination / path.name).write_text(result.text, encoding="utf-8")
        if not args.quiet:
            print(
                f"{path.name}: risk {result.original.risk:.1f} -> {result.rewritten.risk:.1f}",
                file=sys.stderr,
            )
    if not args.quiet:
        print(f"{len(files)} file(s) -> {destination}", file=sys.stderr)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns a process exit code."""
    args = build_parser().parse_args(argv)
    _force_utf8()
    config = _config_from(args)

    if args.score:
        try:
            metrics = measure(_read(args.input))
        except (OSError, UnicodeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(metrics.as_dict(), ensure_ascii=False, indent=2))
        else:
            print(
                f"risk={metrics.risk:.1f} [{verdict(metrics.risk)}]  "
                f"perplexity={metrics.perplexity_proxy:.3f}  "
                f"burstiness={metrics.burstiness:.3f}  "
                f"words={metrics.word_count}  sentences={metrics.sentence_count}"
            )
        return 0

    if args.batch:
        return _batch(args, config)

    try:
        text = _read(args.input)
        if not text.strip():
            print("error: no input text", file=sys.stderr)
            return 2
        result, passes = _rewrite(text, config, args)
    except (RuntimeError, OSError, UnicodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        if args.diff:
            diff = difflib.unified_diff(
                text.splitlines(keepends=True),
                result.text.splitlines(keepends=True),
                fromfile="before",
                tofile="after",
            )
            sys.stderr.writelines(diff)
        sys.stderr.write(
            _report_json(result, passes) if args.json else _report_text(result, passes)
        )

    _write(result.text, args.output)
    return 0
