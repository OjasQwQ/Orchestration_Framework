"""Command-line entry point.

    python run.py --problem "..." --theme "AI for a Smarter Tomorrow"
    python run.py --problem-file scenarios/problem_template.md
    python run.py --problem-file scenarios/problem_template.md --offline
    python run.py --list-tools
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from orchestra import __version__
from orchestra.config import Settings
from orchestra.orchestra import Orchestra
from orchestra.tools import ALL_TOOLS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="Agentic AI Orchestra - modular hub-and-spoke agent system",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--problem", help="Problem statement as a string")
    source.add_argument("--problem-file", help="Path to a text/markdown problem statement")
    parser.add_argument("--theme", default="", help="Competition theme, e.g. 'AI for a Smarter Tomorrow'")
    parser.add_argument(
        "--provider",
        choices=("mock", "openai", "gemini", "openrouter"),
        help="model provider (default: inferred from environment)",
    )
    parser.add_argument("--model", help="Override the model id")
    parser.add_argument("--offline", action="store_true", help="Force the deterministic offline provider")
    parser.add_argument("--quiet", action="store_true", help="Suppress console trace")
    parser.add_argument("--json", action="store_true", help="Print the run manifest as JSON")
    parser.add_argument("--list-tools", action="store_true", help="Show the approved tool catalogue")
    parser.add_argument("--version", action="version", version=f"WIZ-14 Orchestra {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_tools:
        print(f"{'TOOL':<22}{'PERMISSION':<12}DESCRIPTION")
        print("-" * 96)
        for spec in ALL_TOOLS:
            print(f"{spec.name:<22}{spec.permission:<12}{spec.description.splitlines()[0]}")
        return 0

    if args.problem_file:
        path = Path(args.problem_file)
        if not path.exists():
            print(f"error: problem file not found: {path}", file=sys.stderr)
            return 2
        problem = path.read_text(encoding="utf-8")
    elif args.problem:
        problem = args.problem
    else:
        print("error: supply --problem or --problem-file (or --list-tools)", file=sys.stderr)
        return 2

    try:
        settings = Settings.from_env(
            provider=args.provider or None,
            model=args.model or None,
            offline=args.offline,
        )
        orchestra = Orchestra(settings, echo=not args.quiet)
        result = orchestra.run(problem, theme=args.theme)
    except Exception as exc:  # noqa: BLE001
        print(f"\nrun failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.status == "complete" else 1

    print()
    print("=" * 78)
    print(f"  Run folder : {result.run_dir}")
    print(f"  Status     : {result.status}")
    print(f"  Duration   : {result.duration_seconds:.1f}s")
    print(f"  Subtasks   : {len(result.results)}   Tool calls: {result.tool_calls}")
    print(f"  Report     : {result.run_dir / 'final.md'}")
    if result.artifacts:
        print("  Artefacts  :")
        for path in result.artifacts:
            print(f"    - {path}")
    print("=" * 78)
    return 0 if result.status == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
