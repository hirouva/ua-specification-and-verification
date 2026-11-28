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
from bdd_smc.model import Model
from bdd_smc.symbolic import check as symbolic_check
from bdd_smc.symbolic import shortest_counterexample
from bdd_smc.verification_export import export_safety_results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bdd_smc")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list-models")

    check = subparsers.add_parser("check")
    check.add_argument("name")
    check.add_argument("--engine", required=True, choices=("explicit", "symbolic", "both"))

    export = subparsers.add_parser("export-safety")
    export.add_argument("--csv", required=True)
    export.add_argument("--json", required=True)
    export.add_argument("--markdown", default="docs/verification_results.md")

    benchmark = subparsers.add_parser("benchmark")
    benchmark_commands = benchmark.add_subparsers(dest="benchmark_target", required=True)
    toggle = benchmark_commands.add_parser("toggle")
    toggle.add_argument("--sizes", default="4,6,8,10,12")
    toggle.add_argument("--out", required=True)

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if exc.code is not None else 1

    if args.command == "list-models":
        for name in NAMED_MODELS:
            print(name)
        return 0

    if args.command == "benchmark":
        try:
            sizes = _parse_sizes(args.sizes)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        out = Path(args.out)
        try:
            counts = run_toggle(sizes, out)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(
            f"successful={counts.successful} skipped={counts.skipped} "
            f"execution_errors={counts.execution_errors}"
        )
        try:
            plot_toggle_csv(out)
        except Exception as exc:
            print(f"plot failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        return 1 if counts.execution_errors else 0

    if args.command == "export-safety":
        return export_safety_results(
            Path(args.csv),
            Path(args.json),
            markdown_path=Path(args.markdown),
        )

    return run_check(args.name, args.engine)


def _parse_sizes(text: str) -> list[int]:
    sizes: list[int] = []
    for part in text.split(","):
        try:
            sizes.append(int(part))
        except ValueError:
            raise ValueError(f"size must be an integer, got {part!r}") from None
    return sizes


def run_check(name: str, engine: str, *, state_limit: int = 4096) -> int:
    """Run one named model. ``state_limit`` is the explicit search cap."""
    factory = NAMED_MODELS.get(name)
    if factory is None:
        print(f"unknown model: {name}", file=sys.stderr)
        return 1

    model = factory()
    try:
        if engine == "explicit":
            print(explicit_check(model, state_limit=state_limit).result)
            return 0
        if engine == "symbolic":
            verdict = symbolic_check(model).result
            if verdict == "FAIL":
                trace = _trace_for_fail(model)
                if trace is None:
                    return 1
                print(verdict)
                print(_format_trace(trace))
                return 0
            print(verdict)
            return 0
        compared = cross_check(model, state_limit=state_limit)
        if compared.symbolic.result == "FAIL":
            trace = _trace_for_fail(model)
            if trace is None:
                return 1
            print(compared.symbolic.result)
            print(compared.report)
            print(_format_trace(trace))
            return 0
        print(compared.symbolic.result)
        print(compared.report)
        return 0
    except CrossCheckError as exc:
        print(f"cross-check failed: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"check failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


def _trace_for_fail(model: Model) -> tuple[tuple[int, ...], ...] | None:
    trace = shortest_counterexample(model)
    if trace is None:
        print("internal error: symbolic FAIL has no trace", file=sys.stderr)
    return trace


def _format_trace(trace: tuple[tuple[int, ...], ...]) -> str:
    return " -> ".join(
        "(" + ", ".join(str(bit) for bit in state) + ")" for state in trace
    )


if __name__ == "__main__":
    sys.exit(main())
