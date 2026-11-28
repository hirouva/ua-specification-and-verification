"""CLI list-models and check invoke the public engines."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from railroad_state import decode_railroad_state
from test_symbolic_counterexample import _holds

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
    assert names == [
        "mutex-safe",
        "mutex-unsafe",
        "traffic-safe",
        "traffic-dark",
        "traffic-overlap",
        "railroad-textbook",
        "railroad-corrected",
        "traffic-history-safe",
        "traffic-history-unsafe",
        "auth-history-safe",
        "auth-history-unsafe",
    ]
    assert "false-initial" not in result.stdout
    assert "vacuous" not in result.stdout


def test_history_products_both_engines_agree_on_pass_and_fail_traces() -> None:
    """The four named models are compiled products. CLI text stays raw tuples."""
    safe_names = ("traffic-history-safe", "auth-history-safe")
    unsafe_traces = {
        "traffic-history-unsafe": (
            (0, 0, 1, 0, 0),
            (1, 0, 0, 0, 1),
        ),
        "auth-history-unsafe": (
            (0, 0, 0, 0),
            (0, 1, 0, 1),
        ),
    }

    for name in safe_names:
        result = _run("check", name, "--engine", "both")
        assert result.returncode == 0
        assert result.stdout == "PASS\nEngines agree: YES\n"
        assert "->" not in result.stdout

    for name, trace in unsafe_traces.items():
        result = _run("check", name, "--engine", "both")
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert lines[0] == "FAIL"
        assert "PASS" not in result.stdout
        assert "Engines agree: YES" in lines
        assert _printed_trace(result.stdout) == trace


def test_check_railroad_corrected_explicit_reports_pass() -> None:
    result = _run("check", "railroad-corrected", "--engine", "explicit")

    assert result.returncode == 0
    assert result.stdout == "PASS\n"


def test_check_railroad_textbook_both_reports_fail_and_the_unsafe_prefix() -> None:
    result = _run("check", "railroad-textbook", "--engine", "both")
    lines = result.stdout.splitlines()

    assert result.returncode == 0
    assert lines[0] == "FAIL"
    assert "PASS" not in result.stdout
    assert "Engines agree: YES" in lines
    assert tuple(decode_railroad_state(state) for state in _printed_trace(result.stdout)) == (
        ("far", 0, "up"),
        ("near", 1, "up"),
        ("in", 1, "up"),
    )


def test_check_railroad_corrected_both_reports_pass_without_a_counterexample() -> None:
    result = _run("check", "railroad-corrected", "--engine", "both")

    assert result.returncode == 0
    assert result.stdout == "PASS\nEngines agree: YES\n"


def test_check_mutex_safe_explicit_reports_pass() -> None:
    result = _run("check", "mutex-safe", "--engine", "explicit")

    assert result.returncode == 0
    assert "PASS" in result.stdout
    assert "FAIL" not in result.stdout


def test_check_mutex_unsafe_explicit_reports_fail() -> None:
    result = _run("check", "mutex-unsafe", "--engine", "explicit")

    assert result.returncode == 0
    assert result.stdout == "FAIL\n"


def test_check_mutex_safe_symbolic_reports_pass() -> None:
    result = _run("check", "mutex-safe", "--engine", "symbolic")

    assert result.returncode == 0
    assert result.stdout == "PASS\n"
    assert "->" not in result.stdout


def test_check_mutex_unsafe_symbolic_reports_fail() -> None:
    result = _run("check", "mutex-unsafe", "--engine", "symbolic")

    assert result.returncode == 0
    assert "FAIL" in result.stdout
    assert "PASS" not in result.stdout


def _printed_trace(stdout: str) -> tuple[tuple[int, ...], ...]:
    lines = [line for line in stdout.splitlines() if line.startswith("(")]
    assert len(lines) == 1
    states = []
    for part in lines[0].split(" -> "):
        bits = part.strip().removeprefix("(").removesuffix(")")
        states.append(tuple(int(bit) for bit in bits.split(", ")))
    return tuple(states)


def test_symbolic_fail_prints_the_verdict_after_the_trace_is_built(monkeypatch, capsys) -> None:
    import bdd_smc.cli as cli
    from bdd_smc.symbolic import shortest_counterexample as real_trace

    seen: dict[str, str] = {}

    def wrapped(model):
        seen["captured_stdout"] = capsys.readouterr().out
        return real_trace(model)

    monkeypatch.setattr(cli, "shortest_counterexample", wrapped)
    code = cli.run_check("mutex-unsafe", "symbolic")
    after = capsys.readouterr().out

    assert code == 0
    assert seen["captured_stdout"] == ""
    assert after.index("FAIL") < after.index("->")


def test_both_fail_prints_the_verdict_after_the_trace_is_built(monkeypatch, capsys) -> None:
    import bdd_smc.cli as cli
    from bdd_smc.symbolic import shortest_counterexample as real_trace

    seen: dict[str, str] = {}

    def wrapped(model):
        seen["captured_stdout"] = capsys.readouterr().out
        return real_trace(model)

    monkeypatch.setattr(cli, "shortest_counterexample", wrapped)
    code = cli.run_check("mutex-unsafe", "both")
    after = capsys.readouterr().out
    lines = after.splitlines()

    assert code == 0
    assert seen["captured_stdout"] == ""
    assert lines[0] == "FAIL"
    assert "Engines agree: YES" in lines
    assert after.index("FAIL") < after.index("->")


def test_symbolic_fail_prints_a_shortest_trace() -> None:
    from bdd_smc.fixtures import mutex_unsafe

    result = _run("check", "mutex-unsafe", "--engine", "symbolic")
    model = mutex_unsafe()
    trace = _printed_trace(result.stdout)

    assert result.returncode == 0
    assert result.stdout.splitlines()[0] == "FAIL"
    assert len(trace) == 3
    assert trace[0] == (0, 0)
    assert trace[-1] == (1, 1)
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)
    assert _holds(model, model.initial, trace[0])
    assert _holds(model, model.bad, trace[-1])


def test_check_both_mutex_fixtures_report_agreement_and_verdicts() -> None:
    safe = _run("check", "mutex-safe", "--engine", "both")
    unsafe = _run("check", "mutex-unsafe", "--engine", "both")

    assert safe.returncode == 0
    assert safe.stdout == "PASS\nEngines agree: YES\n"

    assert unsafe.returncode == 0
    assert "FAIL" in unsafe.stdout
    assert "PASS" not in unsafe.stdout
    assert "Engines agree: YES" in unsafe.stdout
    assert unsafe.stdout.splitlines()[0] == "FAIL"
    assert "Engines agree: YES" in unsafe.stdout.splitlines()
    trace = _printed_trace(unsafe.stdout)
    from bdd_smc.fixtures import mutex_unsafe

    model = mutex_unsafe()
    assert len(trace) == 3
    assert trace[0] == (0, 0)
    assert trace[-1] == (1, 1)
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)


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


def test_symbolic_fail_without_a_trace_is_an_internal_error(monkeypatch, capsys) -> None:
    import bdd_smc.cli as cli

    monkeypatch.setattr(cli, "shortest_counterexample", lambda _model: None)
    code = cli.main(["check", "mutex-unsafe", "--engine", "symbolic"])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.err.strip() == "internal error: symbolic FAIL has no trace"
    assert "FAIL" not in captured.out
    assert captured.out == ""


def test_both_fail_without_a_trace_is_an_internal_error(monkeypatch, capsys) -> None:
    import bdd_smc.cli as cli

    monkeypatch.setattr(cli, "shortest_counterexample", lambda _model: None)
    code = cli.main(["check", "mutex-unsafe", "--engine", "both"])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.err.strip() == "internal error: symbolic FAIL has no trace"
    assert "FAIL" not in captured.out
    assert captured.out == ""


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


def test_both_disagreement_keeps_the_error_and_prints_no_trace(monkeypatch, capsys) -> None:
    import bdd_smc.cli as cli
    from bdd_smc.cross_check import explicit_check as real_explicit
    from bdd_smc.explicit import Verdict

    traces: list[str] = []

    def disagree(model, **kwargs):
        finished = real_explicit(model, **kwargs)
        return Verdict(
            reachable=finished.reachable,
            result="PASS",
            runtime_seconds=finished.runtime_seconds,
        )

    def record(model):
        traces.append(model.name)
        raise AssertionError("trace requested during disagreement")

    monkeypatch.setattr("bdd_smc.cross_check.explicit_check", disagree)
    monkeypatch.setattr(cli, "shortest_counterexample", record)
    code = cli.main(["check", "mutex-unsafe", "--engine", "both"])
    captured = capsys.readouterr()

    assert code != 0
    assert "cross-check failed:" in captured.err
    assert "verdict mismatch" in captured.err
    assert captured.out == ""
    assert traces == []


def test_both_skipped_limit_prints_a_symbolic_fail_trace(capsys) -> None:
    import bdd_smc.cli as cli
    from bdd_smc.fixtures import mutex_unsafe

    code = cli.run_check("mutex-unsafe", "both", state_limit=1)
    captured = capsys.readouterr()
    model = mutex_unsafe()
    lines = captured.out.splitlines()
    trace = _printed_trace(captured.out)

    assert code == 0
    assert lines[0] == "FAIL"
    assert lines[1] == "Cross-check: SKIPPED (explicit state limit exceeded)"
    assert len(trace) == 3
    assert trace[0] == (0, 0)
    assert trace[-1] == (1, 1)
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)


def test_both_skipped_limit_on_pass_prints_no_trace(capsys) -> None:
    import bdd_smc.cli as cli

    code = cli.run_check("mutex-safe", "both", state_limit=1)
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out == "PASS\nCross-check: SKIPPED (explicit state limit exceeded)\n"


def test_benchmark_rejects_a_size_below_one(tmp_path, capsys) -> None:
    import bdd_smc.cli as cli

    code = cli.main(["benchmark", "toggle", "--sizes", "0,-1", "--out", str(tmp_path / "toggle.csv")])
    captured = capsys.readouterr()

    assert code == 1
    assert "Traceback" not in captured.err
    assert "toggle size must be at least 1" in captured.err
    assert not (tmp_path / "toggle.csv").exists()


def test_benchmark_rejects_a_non_integer_size(tmp_path, capsys) -> None:
    import bdd_smc.cli as cli

    code = cli.main(["benchmark", "toggle", "--sizes", "4,nope", "--out", str(tmp_path / "toggle.csv")])
    captured = capsys.readouterr()

    assert code == 1
    assert "Traceback" not in captured.err
    assert "nope" in captured.err
    assert not (tmp_path / "toggle.csv").exists()


def test_benchmark_command_does_not_generate_a_counterexample(monkeypatch, tmp_path) -> None:
    import bdd_smc.cli as cli

    def boom(*_args, **_kwargs):
        raise AssertionError("benchmark generated a counterexample")

    monkeypatch.setattr("bdd_smc.symbolic.shortest_counterexample", boom)
    monkeypatch.setattr(cli, "shortest_counterexample", boom)
    code = cli.main(["benchmark", "toggle", "--sizes", "1", "--out", str(tmp_path / "toggle.csv")])

    assert code == 0
