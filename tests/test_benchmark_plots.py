"""Plots are a function of a recorded benchmark CSV.

Expected medians are hand-written literals for a tiny CSV. They are not
computed by calling the production median helper.
"""

from __future__ import annotations

import csv
from pathlib import Path

from bdd_smc.plots import plot_toggle_csv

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


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)


def test_plot_toggle_csv_draws_median_series(tmp_path: Path) -> None:
    csv_path = tmp_path / "toggle.csv"
    _write_csv(
        csv_path,
        [
            _row("4", "explicit", "1", "16", "1.0"),
            _row("4", "explicit", "2", "16", "3.0"),
            _row("4", "explicit", "3", "16", "2.0"),
            _row("6", "explicit", "1", "64", "10"),
            _row("6", "explicit", "2", "64", "30"),
            _row("6", "explicit", "3", "64", "20"),
            _row("4", "symbolic", "1", "16", "0.5", nodes="3"),
            _row("4", "symbolic", "2", "16", "1.5", nodes="5"),
            _row("4", "symbolic", "3", "16", "0.4", nodes="4"),
            _row("6", "symbolic", "1", "64", "4", nodes="9"),
            _row("6", "symbolic", "2", "64", "8", nodes="1"),
            _row("6", "symbolic", "3", "64", "6", nodes="7"),
        ],
    )

    plotted = plot_toggle_csv(csv_path)

    runtime_png = tmp_path / "toggle_runtime.png"
    nodes_png = tmp_path / "toggle_reachable_nodes.png"
    assert runtime_png.is_file()
    assert nodes_png.is_file()
    assert plotted.runtime_seconds == {
        "explicit": [(4, 2.0), (6, 20.0)],
        "symbolic": [(4, 0.5), (6, 6.0)],
    }
    assert plotted.reachable_nodes == [(16, 4.0), (64, 7.0)]
    assert list(plotted.runtime_line["explicit"]) == [(4.0, 2.0), (6.0, 20.0)]
    assert list(plotted.runtime_line["symbolic"]) == [(4.0, 0.5), (6.0, 6.0)]
    assert list(plotted.node_line) == [(16.0, 4.0), (64.0, 7.0)]


def _row(
    n: str,
    engine: str,
    run: str,
    states: str,
    runtime: str,
    *,
    nodes: str = "",
) -> dict[str, str]:
    return {
        "model": "toggle",
        "n": n,
        "engine": engine,
        "run": run,
        "verdict": "FAIL",
        "reachable_state_count": states,
        "runtime_seconds": runtime,
        "compile_seconds": "",
        "fixed_point_seconds": "",
        "reachable_bdd_node_count": nodes,
        "transition_bdd_node_count": "",
        "reason": "",
    }
