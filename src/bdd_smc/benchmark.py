"""Record measured toggle_n runs from the existing checkers."""

from __future__ import annotations

import csv
import json
import platform
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

import bdd_smc.explicit as explicit
import bdd_smc.fixtures as fixtures
import bdd_smc.symbolic as symbolic

HEADER = [
    "model",
    "n",
    "engine",
    "run",
    "verdict",
    "reachable_state_count",
    "runtime_seconds",
    "compile_seconds",
    "fixed_point_seconds",
    "reachable_bdd_node_count",
    "transition_bdd_node_count",
    "reason",
]

WARMUP_RUNS = 1
MEASURED_RUNS = 3
DEFAULT_STATE_LIMIT = 4096


def _node_count_cell(count: int | None) -> str:
    if count is None:
        return ""
    return str(count)


def _error_row(n: int, engine: str, run: str, exc: Exception) -> dict[str, str]:
    return {
        "model": "toggle",
        "n": str(n),
        "engine": engine,
        "run": run,
        "verdict": "ERROR",
        "reachable_state_count": "",
        "runtime_seconds": "",
        "compile_seconds": "",
        "fixed_point_seconds": "",
        "reachable_bdd_node_count": "",
        "transition_bdd_node_count": "",
        "reason": f"{type(exc).__name__}: {exc}",
    }


@dataclass(frozen=True)
class BenchmarkCounts:
    """Measured PASS/FAIL rows, SKIPPED_LIMIT rows, and ERROR rows including warmup."""

    successful: int
    skipped: int
    execution_errors: int


def _counts(rows: list[dict[str, str]]) -> BenchmarkCounts:
    successful = sum(1 for row in rows if row["verdict"] in {"PASS", "FAIL"})
    skipped = sum(1 for row in rows if row["verdict"] == "SKIPPED_LIMIT")
    execution_errors = sum(1 for row in rows if row["verdict"] == "ERROR")
    return BenchmarkCounts(
        successful=successful,
        skipped=skipped,
        execution_errors=execution_errors,
    )


def run_toggle(sizes: list[int], out: Path, *, state_limit: int = DEFAULT_STATE_LIMIT) -> BenchmarkCounts:
    """Discard one warmup per size and engine, then store three measured runs.

    A raised warmup or measured run becomes an ``ERROR`` row. The rest of the
    schedule still runs, and the CSV and metadata are written at the end.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, str]] = []
    for n in sizes:
        model = fixtures.toggle_n(n)
        for _ in range(WARMUP_RUNS):
            try:
                explicit.check(model, state_limit=state_limit)
            except Exception as exc:
                rows.append(_error_row(n, "explicit", "warmup", exc))
        for run in range(1, MEASURED_RUNS + 1):
            try:
                verdict = explicit.check(model, state_limit=state_limit)
            except Exception as exc:
                rows.append(_error_row(n, "explicit", str(run), exc))
                continue
            rows.append(
                {
                    "model": "toggle",
                    "n": str(n),
                    "engine": "explicit",
                    "run": str(run),
                    "verdict": verdict.result,
                    "reachable_state_count": str(len(verdict.reachable)),
                    "runtime_seconds": repr(verdict.runtime_seconds),
                    "compile_seconds": "",
                    "fixed_point_seconds": "",
                    "reachable_bdd_node_count": "",
                    "transition_bdd_node_count": "",
                    "reason": verdict.reason,
                }
            )
        for _ in range(WARMUP_RUNS):
            try:
                symbolic.check(model)
            except Exception as exc:
                rows.append(_error_row(n, "symbolic", "warmup", exc))
        for run in range(1, MEASURED_RUNS + 1):
            try:
                result = symbolic.check(model)
            except Exception as exc:
                rows.append(_error_row(n, "symbolic", str(run), exc))
                continue
            rows.append(
                {
                    "model": "toggle",
                    "n": str(n),
                    "engine": "symbolic",
                    "run": str(run),
                    "verdict": result.result,
                    "reachable_state_count": str(result.reachable_state_count),
                    "runtime_seconds": repr(result.runtime_seconds),
                    "compile_seconds": repr(result.compile_seconds),
                    "fixed_point_seconds": repr(result.fixed_point_seconds),
                    "reachable_bdd_node_count": _node_count_cell(result.reachable_bdd_node_count),
                    "transition_bdd_node_count": _node_count_cell(result.transition_bdd_node_count),
                    "reason": "",
                }
            )

    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)

    sidecar = {
        "python_version": platform.python_version(),
        "oxidd_version": version("oxidd"),
        "platform": platform.platform(),
        "sizes": list(sizes),
        "warmup_runs_discarded": WARMUP_RUNS,
        "measured_runs": MEASURED_RUNS,
        "explicit_state_limit": state_limit,
        "bad_predicate": "all-bits-true",
        "variable_order": "interleaved",
    }
    out.with_suffix(".meta.json").write_text(json.dumps(sidecar, indent=2) + "\n")
    return _counts(rows)
