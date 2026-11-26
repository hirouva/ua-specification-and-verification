"""CLI list-models and check invoke the public engines."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "bdd_smc", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def test_list_models_lists_mutex_fixtures_and_not_the_false_initial_helper() -> None:
    result = _run("list-models")

    assert result.returncode == 0
    names = result.stdout.split()
    assert names == ["mutex-safe", "mutex-unsafe"]
    assert "false-initial" not in result.stdout
    assert "vacuous" not in result.stdout


def test_check_mutex_safe_explicit_reports_pass() -> None:
    result = _run("check", "mutex-safe", "--engine", "explicit")

    assert result.returncode == 0
    assert "PASS" in result.stdout
    assert "FAIL" not in result.stdout


def test_check_mutex_unsafe_explicit_reports_fail() -> None:
    result = _run("check", "mutex-unsafe", "--engine", "explicit")

    assert result.returncode == 0
    assert "FAIL" in result.stdout
    assert "PASS" not in result.stdout


def test_check_mutex_safe_symbolic_reports_pass() -> None:
    result = _run("check", "mutex-safe", "--engine", "symbolic")

    assert result.returncode == 0
    assert "PASS" in result.stdout
    assert "FAIL" not in result.stdout


def test_check_mutex_unsafe_symbolic_reports_fail() -> None:
    result = _run("check", "mutex-unsafe", "--engine", "symbolic")

    assert result.returncode == 0
    assert "FAIL" in result.stdout
    assert "PASS" not in result.stdout


def test_check_both_mutex_fixtures_report_agreement_and_verdicts() -> None:
    safe = _run("check", "mutex-safe", "--engine", "both")
    unsafe = _run("check", "mutex-unsafe", "--engine", "both")

    assert safe.returncode == 0
    assert "PASS" in safe.stdout
    assert "FAIL" not in safe.stdout
    assert "Engines agree: YES" in safe.stdout

    assert unsafe.returncode == 0
    assert "FAIL" in unsafe.stdout
    assert "PASS" not in unsafe.stdout
    assert "Engines agree: YES" in unsafe.stdout


def test_missing_engine_invalid_engine_and_unknown_model_exit_nonzero() -> None:
    missing = _run("check", "mutex-safe")
    invalid = _run("check", "mutex-safe", "--engine", "bdd")
    unknown = _run("check", "not-a-model", "--engine", "explicit")

    for result in (missing, invalid, unknown):
        assert result.returncode != 0
        assert "PASS" not in result.stdout
        assert "FAIL" not in result.stdout
        assert result.stderr.strip()

    assert "engine" in missing.stderr.lower()
    assert "bdd" in invalid.stderr
    assert "unknown model: not-a-model" in unknown.stderr


def test_backend_failure_exits_nonzero_with_diagnostic(monkeypatch, capsys) -> None:
    import bdd_smc.cli as cli

    def boom(_model):
        raise RuntimeError("oxidd manager failed")

    monkeypatch.setattr(cli, "symbolic_check", boom)
    code = cli.main(["check", "mutex-safe", "--engine", "symbolic"])
    captured = capsys.readouterr()

    assert code != 0
    assert "oxidd manager failed" in captured.err
    assert "PASS" not in captured.out
    assert "FAIL" not in captured.out
