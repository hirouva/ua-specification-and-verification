"""Command-line list-models and check."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from bdd_smc.benchmark import run_toggle
from bdd_smc.plots import plot_toggle_csv
from bdd_smc.cross_check import CrossCheckError, cross_check
from bdd_smc.explicit import check as explicit_check
from bdd_smc.fixtures import NAMED_MODELS
from bdd_smc.symbolic import check as symbolic_check


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bdd_smc")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list-models")

    check = subparsers.add_parser("check")
    check.add_argument("name")
    check.add_argument("--engine", required=True, choices=("explicit", "symbolic", "both"))

    benchmark = subparsers.add_parser("benchmark")
    benchmark_commands = benchmark.add_subparsers(dest="benchmark_target", required=True)
    toggle = benchmark_commands.add_parser("toggle")
    toggle.add_argument("--sizes", default="4,6,8,10,12")
    toggle.add_argument("--out", required=True)
    toggle.add_argument("--state-limit", type=int, default=4096)

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if exc.code is not None else 1

    if args.command == "list-models":
        for name in NAMED_MODELS:
            print(name)
        return 0

    if args.command == "benchmark":
        sizes = [int(part) for part in args.sizes.split(",")]
        out = Path(args.out)
        run_toggle(sizes, out, state_limit=args.state_limit)
        plot_toggle_csv(out)
        return 0

    factory = NAMED_MODELS.get(args.name)
    if factory is None:
        print(f"unknown model: {args.name}", file=sys.stderr)
        return 1

    model = factory()
    try:
        if args.engine == "explicit":
            print(explicit_check(model).result)
            return 0
        if args.engine == "symbolic":
            print(symbolic_check(model).result)
            return 0
        compared = cross_check(model)
        print(compared.symbolic.result)
        print(compared.report)
        return 0
    except CrossCheckError as exc:
        print(f"cross-check failed: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"check failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
