"""Draw toggle benchmark plots from a recorded CSV."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import csv

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from bdd_smc.benchmark import MEASURED_RUNS


@dataclass(frozen=True)
class RuntimeMedianMark:
    """How complete one plotted runtime median is."""

    n: int
    valid_measured_runs: int
    incomplete: bool
    unsuccessful_warmup: bool


@dataclass(frozen=True)
class TogglePlots:
    """Median series passed to matplotlib, and the lines matplotlib drew."""

    runtime_seconds: dict[str, list[tuple[int, float]]]
    runtime_marks: dict[str, list[RuntimeMedianMark]]
    reachable_nodes: list[tuple[int, float]]
    runtime_lines: dict[str, Line2D]
    node_line: Line2D


def plot_toggle_csv(csv_path: Path) -> TogglePlots:
    """Write median runtime and reachable-node plots beside ``csv_path``."""
    rows = _read_rows(csv_path)
    runtime = _median_runtime(rows)
    marks = _runtime_marks(rows)
    nodes = _median_reachable_nodes(rows)

    runtime_png = csv_path.with_name(f"{csv_path.stem}_runtime.png")
    nodes_png = csv_path.with_name(f"{csv_path.stem}_reachable_nodes.png")

    runtime_figure, runtime_axes = plt.subplots()
    runtime_lines: dict[str, Line2D] = {}
    for engine in ("explicit", "symbolic"):
        series = runtime[engine]
        drawn, = runtime_axes.plot(
            [n for n, _ in series],
            [seconds for _, seconds in series],
            marker="o",
            label=engine,
        )
        runtime_lines[engine] = drawn
        marks_for_n = {mark.n: mark for mark in marks[engine]}
        for n, seconds in series:
            runtime_axes.annotate(str(marks_for_n[n].valid_measured_runs), (n, seconds))
    runtime_axes.set_xlabel("n")
    runtime_axes.set_ylabel("median runtime_seconds")
    runtime_axes.set_title(_runtime_title(marks))
    runtime_axes.legend()
    runtime_figure.tight_layout()
    runtime_figure.savefig(runtime_png)
    plt.close(runtime_figure)

    nodes_figure, nodes_axes = plt.subplots()
    drawn_nodes, = nodes_axes.plot(
        [states for states, _ in nodes],
        [count for _, count in nodes],
        marker="o",
    )
    nodes_axes.set_xlabel("reachable state count")
    nodes_axes.set_ylabel("median reachable BDD node count")
    nodes_figure.tight_layout()
    nodes_figure.savefig(nodes_png)
    plt.close(nodes_figure)

    return TogglePlots(
        runtime_seconds=runtime,
        runtime_marks=marks,
        reachable_nodes=nodes,
        runtime_lines=runtime_lines,
        node_line=drawn_nodes,
    )


def _read_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    count = len(ordered)
    middle = count // 2
    if count % 2 == 1:
        return float(ordered[middle])
    return float(ordered[middle - 1] + ordered[middle]) / 2


def _completed(row: dict[str, str]) -> bool:
    return row["verdict"] in {"PASS", "FAIL"} and row["runtime_seconds"] != ""


def _median_runtime(rows: list[dict[str, str]]) -> dict[str, list[tuple[int, float]]]:
    grouped: dict[tuple[str, int], list[float]] = defaultdict(list)
    for row in rows:
        if not _completed(row):
            continue
        grouped[(row["engine"], int(row["n"]))].append(float(row["runtime_seconds"]))
    series: dict[str, list[tuple[int, float]]] = {"explicit": [], "symbolic": []}
    for engine in ("explicit", "symbolic"):
        sizes = sorted({n for eng, n in grouped if eng == engine})
        series[engine] = [(n, _median(grouped[(engine, n)])) for n in sizes]
    return series


def _runtime_marks(rows: list[dict[str, str]]) -> dict[str, list[RuntimeMedianMark]]:
    counts: dict[tuple[str, int], int] = defaultdict(int)
    present: set[tuple[str, int]] = set()
    warmup_failed: set[tuple[str, int]] = set()
    for row in rows:
        key = (row["engine"], int(row["n"]))
        present.add(key)
        if row["run"] == "warmup" and row["verdict"] == "ERROR":
            warmup_failed.add(key)
        if _completed(row):
            counts[key] += 1
    marks: dict[str, list[RuntimeMedianMark]] = {"explicit": [], "symbolic": []}
    for engine in ("explicit", "symbolic"):
        sizes = sorted(n for eng, n in present if eng == engine)
        marks[engine] = [
            RuntimeMedianMark(
                n=n,
                valid_measured_runs=counts[(engine, n)],
                incomplete=counts[(engine, n)] < MEASURED_RUNS,
                unsuccessful_warmup=(engine, n) in warmup_failed,
            )
            for n in sizes
        ]
    return marks


def _runtime_title(marks: dict[str, list[RuntimeMedianMark]]) -> str:
    parts: list[str] = []
    for engine in ("explicit", "symbolic"):
        for mark in marks[engine]:
            noun = "run" if mark.valid_measured_runs == 1 else "runs"
            label = f"{engine} n={mark.n}: {mark.valid_measured_runs} {noun}"
            notes: list[str] = []
            if mark.incomplete:
                notes.append("incomplete")
            if mark.unsuccessful_warmup:
                notes.append("unsuccessful warmup")
            if notes:
                label = f"{label}, {', '.join(notes)}"
            parts.append(label)
    return "; ".join(parts)


def _median_reachable_nodes(rows: list[dict[str, str]]) -> list[tuple[int, float]]:
    nodes: dict[int, list[float]] = defaultdict(list)
    states: dict[int, list[float]] = defaultdict(list)
    for row in rows:
        if row["engine"] != "symbolic" or not _completed(row):
            continue
        if row["reachable_bdd_node_count"] == "":
            continue
        size = int(row["n"])
        nodes[size].append(float(row["reachable_bdd_node_count"]))
        states[size].append(float(row["reachable_state_count"]))
    points: list[tuple[int, float]] = []
    for size in sorted(nodes):
        points.append((int(_median(states[size])), _median(nodes[size])))
    return points
