"""Benchmark command protocol for toggle_n.

The command orchestrates the existing explicit and symbolic checkers.
Expected verdicts, state counts, and BDD node counts are literals for n=1.
The sizes 4, 6, 8, 10, and 12 are not executed here.
"""

from __future__ import annotations

import csv
import json
import platform
from importlib.metadata import version
from pathlib import Path

from bdd_smc.benchmark import HEADER, run_toggle
from bdd_smc.cli import main
from bdd_smc.explicit import check as explicit_check
from bdd_smc.fixtures import toggle_n
from bdd_smc.symbolic import check as symbolic_check


def test_toggle_benchmark_discards_one_warmup_and_records_three_runs(monkeypatch, tmp_path: Path) -> None:
    model = toggle_n(1)
    explicit_calls: list[object] = []
    symbolic_calls: list[object] = []

    def counted_explicit(seen, **kwargs):
        explicit_calls.append((seen, kwargs.get("state_limit")))
        return explicit_check(seen, state_limit=kwargs.get("state_limit", 4096))

    def counted_symbolic(seen):
        symbolic_calls.append(seen)
        return symbolic_check(seen)

    monkeypatch.setattr("bdd_smc.explicit.check", counted_explicit)
    monkeypatch.setattr("bdd_smc.symbolic.check", counted_symbolic)
    monkeypatch.setattr("bdd_smc.fixtures.toggle_n", lambda n: model if n == 1 else toggle_n(n))

    out = tmp_path / "toggle.csv"
    code = main(["benchmark", "toggle", "--sizes", "1", "--out", str(out)])

    assert code == 0
    assert explicit_calls == [(model, 4096)] * 4
    assert symbolic_calls == [model] * 4

    with out.open(newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert list(rows[0]) == HEADER
    assert len(rows) == 6
    assert [row["engine"] for row in rows] == ["explicit"] * 3 + ["symbolic"] * 3
    assert [row["run"] for row in rows] == ["1", "2", "3", "1", "2", "3"]

    for row in rows:
        assert row["model"] == "toggle"
        assert row["n"] == "1"
        assert row["verdict"] == "FAIL"
        assert row["reachable_state_count"] == "2"
        assert row["reason"] == ""
        assert float(row["runtime_seconds"]) >= 0

    for row in rows[:3]:
        assert row["compile_seconds"] == ""
        assert row["fixed_point_seconds"] == ""
        assert row["reachable_bdd_node_count"] == ""
        assert row["transition_bdd_node_count"] == ""

    for row in rows[3:]:
        assert float(row["compile_seconds"]) >= 0
        assert float(row["fixed_point_seconds"]) >= 0
        assert row["reachable_bdd_node_count"] == "1"
        assert row["transition_bdd_node_count"] == "5"

    meta = json.loads((tmp_path / "toggle.meta.json").read_text())
    assert meta == {
        "python_version": platform.python_version(),
        "oxidd_version": version("oxidd"),
        "platform": platform.platform(),
        "sizes": [1],
        "warmup_runs_discarded": 1,
        "measured_runs": 3,
        "explicit_state_limit": 4096,
        "bad_predicate": "all-bits-true",
        "variable_order": "interleaved",
    }


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def test_state_limit_below_reachable_count_keeps_skipped_row(tmp_path: Path) -> None:
    out = tmp_path / "toggle.csv"
    counts = run_toggle([1], out, state_limit=1)
    rows = _rows(out)
    explicit = [row for row in rows if row["engine"] == "explicit"]
    symbolic = [row for row in rows if row["engine"] == "symbolic"]

    assert len(explicit) == 3
    assert len(symbolic) == 3
    for row in explicit:
        assert row["run"] in {"1", "2", "3"}
        assert row["verdict"] == "SKIPPED_LIMIT"
        assert row["reachable_state_count"] == "1"
        assert row["reason"] == "explicit search reached the state limit before it finished"
    for row in symbolic:
        assert row["verdict"] == "FAIL"
        assert row["reachable_state_count"] == "2"
        assert row["reason"] == ""

    meta = json.loads((tmp_path / "toggle.meta.json").read_text())
    assert meta["explicit_state_limit"] == 1
    assert counts.successful == 3
    assert counts.skipped == 3
    assert counts.execution_errors == 0


def test_warmup_exception_is_recorded_and_later_runs_remain(monkeypatch, tmp_path: Path) -> None:
    calls = {"explicit": 0}

    def exploding_explicit(model, **kwargs):
        calls["explicit"] += 1
        if calls["explicit"] == 1:
            raise RuntimeError("warmup broke")
        return explicit_check(model, state_limit=kwargs.get("state_limit", 4096))

    monkeypatch.setattr("bdd_smc.explicit.check", exploding_explicit)

    out = tmp_path / "toggle.csv"
    run_toggle([1], out)
    rows = _rows(out)

    warmup = [row for row in rows if row["engine"] == "explicit" and row["run"] == "warmup"]
    assert len(warmup) == 1
    assert warmup[0]["verdict"] == "ERROR"
    assert warmup[0]["runtime_seconds"] == ""
    assert "RuntimeError" in warmup[0]["reason"]
    assert "warmup broke" in warmup[0]["reason"]

    explicit_measured = [row for row in rows if row["engine"] == "explicit" and row["run"] in {"1", "2", "3"}]
    symbolic = [row for row in rows if row["engine"] == "symbolic"]
    assert [row["run"] for row in explicit_measured] == ["1", "2", "3"]
    assert [row["verdict"] for row in explicit_measured] == ["FAIL", "FAIL", "FAIL"]
    assert [row["run"] for row in symbolic] == ["1", "2", "3"]
    assert [row["verdict"] for row in symbolic] == ["FAIL", "FAIL", "FAIL"]
    assert (tmp_path / "toggle.meta.json").is_file()


def test_measured_run_exception_keeps_sibling_rows(monkeypatch, tmp_path: Path) -> None:
    calls = {"explicit": 0}

    def exploding_explicit(model, **kwargs):
        calls["explicit"] += 1
        if calls["explicit"] == 2:
            raise ValueError("run 1 broke")
        return explicit_check(model, state_limit=kwargs.get("state_limit", 4096))

    monkeypatch.setattr("bdd_smc.explicit.check", exploding_explicit)

    out = tmp_path / "toggle.csv"
    run_toggle([1], out)
    explicit = [row for row in _rows(out) if row["engine"] == "explicit"]

    assert [row["run"] for row in explicit] == ["1", "2", "3"]
    failed = explicit[0]
    assert failed["verdict"] == "ERROR"
    assert failed["runtime_seconds"] == ""
    assert "ValueError" in failed["reason"]
    assert "run 1 broke" in failed["reason"]
    assert [row["verdict"] for row in explicit[1:]] == ["FAIL", "FAIL"]
    assert all(row["runtime_seconds"] != "" for row in explicit[1:])
    symbolic = [row for row in _rows(out) if row["engine"] == "symbolic"]
    assert [row["run"] for row in symbolic] == ["1", "2", "3"]


def test_benchmark_exits_zero_when_clean_and_one_after_an_error(monkeypatch, tmp_path: Path, capsys) -> None:
    clean = tmp_path / "clean.csv"
    code = main(["benchmark", "toggle", "--sizes", "1", "--out", str(clean)])
    printed = capsys.readouterr().out
    assert code == 0
    assert clean.is_file()
    assert (tmp_path / "clean.meta.json").is_file()
    assert "successful=6" in printed
    assert "skipped=0" in printed
    assert "execution_errors=0" in printed

    calls = {"explicit": 0}

    def exploding_explicit(model, **kwargs):
        calls["explicit"] += 1
        if calls["explicit"] == 1:
            raise RuntimeError("warmup broke")
        return explicit_check(model, state_limit=kwargs.get("state_limit", 4096))

    monkeypatch.setattr("bdd_smc.explicit.check", exploding_explicit)
    broken = tmp_path / "broken.csv"
    code = main(["benchmark", "toggle", "--sizes", "1", "--out", str(broken)])
    printed = capsys.readouterr().out
    assert broken.is_file()
    assert (tmp_path / "broken.meta.json").is_file()
    assert code == 1
    assert "successful=6" in printed
    assert "skipped=0" in printed
    assert "execution_errors=1" in printed


def test_later_size_is_recorded_when_an_earlier_run_raises(monkeypatch, tmp_path: Path) -> None:
    calls = {"explicit": 0}

    def exploding_explicit(model, **kwargs):
        calls["explicit"] += 1
        if calls["explicit"] == 1:
            raise RuntimeError("first size broke")
        return explicit_check(model, state_limit=kwargs.get("state_limit", 4096))

    monkeypatch.setattr("bdd_smc.explicit.check", exploding_explicit)

    out = tmp_path / "toggle.csv"
    run_toggle([1, 2], out)
    rows = _rows(out)
    later = [row for row in rows if row["n"] == "2"]

    assert any(row["n"] == "1" and row["verdict"] == "ERROR" for row in rows)
    assert [row["run"] for row in later if row["engine"] == "explicit"] == ["1", "2", "3"]
    assert [row["run"] for row in later if row["engine"] == "symbolic"] == ["1", "2", "3"]
    assert all(row["verdict"] == "FAIL" for row in later)


def test_plot_failure_still_exits_one_when_a_run_raised(monkeypatch, tmp_path: Path) -> None:
    def exploding_explicit(model, **kwargs):
        raise RuntimeError("warmup broke")

    def exploding_plot(csv_path):
        raise RuntimeError("plot broke")

    monkeypatch.setattr("bdd_smc.explicit.check", exploding_explicit)
    monkeypatch.setattr("bdd_smc.cli.plot_toggle_csv", exploding_plot)

    out = tmp_path / "broken.csv"
    code = main(["benchmark", "toggle", "--sizes", "1", "--out", str(out)])

    assert out.is_file()
    assert code == 1


def test_completed_explicit_run_at_the_state_limit_is_fail(tmp_path: Path) -> None:
    out = tmp_path / "toggle.csv"
    run_toggle([1], out, state_limit=2)
    explicit = [row for row in _rows(out) if row["engine"] == "explicit"]

    assert len(explicit) == 3
    for row in explicit:
        assert row["verdict"] == "FAIL"
        assert row["reachable_state_count"] == "2"
        assert row["reason"] == ""
