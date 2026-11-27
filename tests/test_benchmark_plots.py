"""Plots are a function of a recorded benchmark CSV.

Expected medians are hand-written literals for a tiny CSV. They are not
computed by calling the production median helper.
"""

from __future__ import annotations

import csv
from pathlib import Path

from bdd_smc.benchmark import HEADER
from bdd_smc.plots import RuntimeMedianMark, TogglePlots, plot_toggle_csv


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
    assert [tuple(point) for point in plotted.runtime_lines["explicit"].get_xydata()] == [
        (4.0, 2.0),
        (6.0, 20.0),
    ]
    assert [tuple(point) for point in plotted.runtime_lines["symbolic"].get_xydata()] == [
        (4.0, 0.5),
        (6.0, 6.0),
    ]
    assert [tuple(point) for point in plotted.node_line.get_xydata()] == [
        (16.0, 4.0),
        (64.0, 7.0),
    ]


def test_median_plots_use_only_completed_rows_with_a_runtime(tmp_path: Path) -> None:
    """PASS and FAIL with a runtime move the median. Skips, blanks, and errors do not."""
    csv_path = tmp_path / "mixed.csv"
    _write_csv(
        csv_path,
        [
            _row("4", "explicit", "1", "16", "10", verdict="FAIL"),
            _row("4", "explicit", "2", "16", "30", verdict="PASS"),
            _row("4", "explicit", "3", "16", "0", verdict="SKIPPED_LIMIT", reason="limit"),
            _row("4", "explicit", "4", "16", "", verdict="FAIL"),
            _row("4", "explicit", "5", "16", "1", verdict="ERROR", reason="execution error"),
            _row("4", "symbolic", "1", "16", "4", nodes="2", verdict="FAIL"),
            _row("4", "symbolic", "2", "16", "8", nodes="6", verdict="PASS"),
            _row(
                "4",
                "symbolic",
                "3",
                "16",
                "1",
                nodes="100",
                verdict="SKIPPED_LIMIT",
                reason="limit",
            ),
            _row("4", "symbolic", "4", "16", "", nodes="50", verdict="PASS"),
            _row(
                "4",
                "symbolic",
                "5",
                "99",
                "0.1",
                nodes="1",
                verdict="ERROR",
                reason="execution error",
            ),
        ],
    )

    plotted = plot_toggle_csv(csv_path)

    assert plotted.runtime_seconds == {
        "explicit": [(4, 20.0)],
        "symbolic": [(4, 6.0)],
    }
    assert plotted.reachable_nodes == [(16, 4.0)]


def test_runtime_points_report_sample_size_and_warmup_failure(tmp_path: Path) -> None:
    """Each runtime point says how many measured runs it used.

    Fewer than three is incomplete. A warmup ERROR on that engine and n is an
    unsuccessful warmup. Those marks are read from the plot result, and the
    figure annotates only the conditions that hold.
    """
    csv_path = tmp_path / "marks.csv"
    _write_csv(
        csv_path,
        [
            _row("4", "explicit", "warmup", "16", "", verdict="ERROR", reason="RuntimeError: boom"),
            _row("4", "explicit", "1", "16", "1.0"),
            _row("4", "explicit", "2", "16", "3.0"),
            _row("4", "explicit", "3", "16", "2.0"),
            _row("6", "explicit", "1", "64", "10"),
            _row("6", "explicit", "2", "64", "30"),
            _row("6", "explicit", "3", "64", "", verdict="ERROR", reason="RuntimeError: boom"),
            _row("4", "symbolic", "1", "16", "4", nodes="2"),
            _row("4", "symbolic", "2", "16", "0", verdict="SKIPPED_LIMIT", reason="limit"),
            _row("4", "symbolic", "3", "16", "1", verdict="ERROR", reason="RuntimeError: boom"),
        ],
    )

    plotted = plot_toggle_csv(csv_path)

    assert plotted.runtime_seconds == {
        "explicit": [(4, 2.0), (6, 20.0)],
        "symbolic": [(4, 4.0)],
    }
    assert plotted.runtime_marks == {
        "explicit": [
            RuntimeMedianMark(
                n=4,
                valid_measured_runs=3,
                incomplete=False,
                unsuccessful_warmup=True,
            ),
            RuntimeMedianMark(
                n=6,
                valid_measured_runs=2,
                incomplete=True,
                unsuccessful_warmup=False,
            ),
        ],
        "symbolic": [
            RuntimeMedianMark(
                n=4,
                valid_measured_runs=1,
                incomplete=True,
                unsuccessful_warmup=False,
            ),
        ],
    }
    assert plotted.runtime_lines["explicit"].axes.get_title() == "Median Total Runtime"
    annotations = _runtime_annotation_texts(plotted)
    assert "unsuccessful warmup" in annotations
    assert "incomplete" in annotations


def _runtime_annotation_texts(plotted: TogglePlots) -> list[str]:
    axes = plotted.runtime_lines["explicit"].axes
    return [text.get_text() for text in axes.texts]


def test_complete_table_uses_short_runtime_title_without_annotations(tmp_path: Path) -> None:
    """Three valid runs and no warmup error keep the short title and stay quiet."""
    csv_path = tmp_path / "complete.csv"
    _write_csv(
        csv_path,
        [
            _row("4", "explicit", "1", "16", "1.0"),
            _row("4", "explicit", "2", "16", "3.0"),
            _row("4", "explicit", "3", "16", "2.0"),
            _row("4", "symbolic", "1", "16", "0.5", nodes="3"),
            _row("4", "symbolic", "2", "16", "1.5", nodes="5"),
            _row("4", "symbolic", "3", "16", "0.4", nodes="4"),
        ],
    )

    plotted = plot_toggle_csv(csv_path)

    assert plotted.runtime_lines["explicit"].axes.get_title() == "Median Total Runtime"
    annotations = " ".join(_runtime_annotation_texts(plotted))
    assert "incomplete" not in annotations
    assert "unsuccessful warmup" not in annotations


def test_fewer_than_three_valid_runs_annotates_incomplete(tmp_path: Path) -> None:
    """A size with fewer than three valid measured runs is marked incomplete."""
    csv_path = tmp_path / "incomplete.csv"
    _write_csv(
        csv_path,
        [
            _row("4", "explicit", "1", "16", "1.0"),
            _row("4", "explicit", "2", "16", "3.0"),
            _row("4", "symbolic", "1", "16", "0.5", nodes="3"),
            _row("4", "symbolic", "2", "16", "1.5", nodes="5"),
            _row("4", "symbolic", "3", "16", "0.4", nodes="4"),
        ],
    )

    plotted = plot_toggle_csv(csv_path)

    assert "incomplete" in _runtime_annotation_texts(plotted)


def test_warmup_error_annotates_unsuccessful_warmup(tmp_path: Path) -> None:
    """A warmup ERROR is annotated, and a table without one stays quiet."""
    failed = tmp_path / "warmup-error.csv"
    _write_csv(
        failed,
        [
            _row("4", "explicit", "warmup", "16", "", verdict="ERROR", reason="RuntimeError: boom"),
            _row("4", "explicit", "1", "16", "1.0"),
            _row("4", "explicit", "2", "16", "3.0"),
            _row("4", "explicit", "3", "16", "2.0"),
            _row("4", "symbolic", "1", "16", "0.5", nodes="3"),
            _row("4", "symbolic", "2", "16", "1.5", nodes="5"),
            _row("4", "symbolic", "3", "16", "0.4", nodes="4"),
        ],
    )
    clean = tmp_path / "no-warmup-error.csv"
    _write_csv(
        clean,
        [
            _row("4", "explicit", "warmup", "16", "0.1"),
            _row("4", "explicit", "1", "16", "1.0"),
            _row("4", "explicit", "2", "16", "3.0"),
            _row("4", "explicit", "3", "16", "2.0"),
            _row("4", "symbolic", "1", "16", "0.5", nodes="3"),
            _row("4", "symbolic", "2", "16", "1.5", nodes="5"),
            _row("4", "symbolic", "3", "16", "0.4", nodes="4"),
        ],
    )

    with_error = plot_toggle_csv(failed)
    without_error = plot_toggle_csv(clean)

    assert "unsuccessful warmup" in _runtime_annotation_texts(with_error)
    assert "unsuccessful warmup" not in _runtime_annotation_texts(without_error)


def test_warmup_error_with_no_completed_runs_stays_on_the_figure(tmp_path: Path) -> None:
    """A warmup ERROR and zero PASS/FAIL runs is still incomplete and unsuccessful.

    The median series has no point for that engine and size. The plot result
    and a figure annotation still name it.
    """
    csv_path = tmp_path / "warmup-only.csv"
    _write_csv(
        csv_path,
        [
            _row("4", "explicit", "warmup", "", "", verdict="ERROR", reason="RuntimeError: boom"),
            _row("4", "symbolic", "1", "16", "0.5", nodes="3"),
            _row("4", "symbolic", "2", "16", "1.5", nodes="5"),
            _row("4", "symbolic", "3", "16", "0.4", nodes="4"),
        ],
    )

    plotted = plot_toggle_csv(csv_path)

    assert plotted.runtime_seconds["explicit"] == []
    assert plotted.runtime_marks["explicit"] == [
        RuntimeMedianMark(
            n=4,
            valid_measured_runs=0,
            incomplete=True,
            unsuccessful_warmup=True,
        )
    ]
    annotations = _runtime_annotation_texts(plotted)
    assert "incomplete, unsuccessful warmup" in annotations


def _row(
    n: str,
    engine: str,
    run: str,
    states: str,
    runtime: str,
    *,
    nodes: str = "",
    verdict: str = "FAIL",
    reason: str = "",
) -> dict[str, str]:
    return {
        "model": "toggle",
        "n": n,
        "engine": engine,
        "run": run,
        "verdict": verdict,
        "reachable_state_count": states,
        "runtime_seconds": runtime,
        "compile_seconds": "",
        "fixed_point_seconds": "",
        "reachable_bdd_node_count": nodes,
        "transition_bdd_node_count": "",
        "reason": reason,
    }
