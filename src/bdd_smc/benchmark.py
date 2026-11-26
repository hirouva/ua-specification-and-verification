"""Record measured toggle_n runs from the existing checkers."""

from __future__ import annotations

import csv
import json
import platform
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


def run_toggle(sizes: list[int], out: Path, *, state_limit: int = DEFAULT_STATE_LIMIT) -> None:
    """Discard one warmup per size and engine, then store three measured runs."""
    out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, str]] = []
    for n in sizes:
        model = fixtures.toggle_n(n)
        for _ in range(WARMUP_RUNS):
            explicit.check(model, state_limit=state_limit)
        for run in range(1, MEASURED_RUNS + 1):
            verdict = explicit.check(model, state_limit=state_limit)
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
            symbolic.check(model)
        for run in range(1, MEASURED_RUNS + 1):
            result = symbolic.check(model)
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
                    "reachable_bdd_node_count": str(result.reachable_bdd_node_count),
                    "transition_bdd_node_count": (
                        ""
                        if result.transition_bdd_node_count is None
                        else str(result.transition_bdd_node_count)
                    ),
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
