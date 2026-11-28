"""Traffic-light models on the public checker.

Variables are ordered red, yellow, green. The safe model starts at green and
only cycles green, yellow, red. Expected states are literals from that cycle.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections import deque
from pathlib import Path

import pytest

from bdd_smc.cross_check import cross_check
from bdd_smc.explicit import check as explicit_check
from bdd_smc.expressions import evaluate
from bdd_smc.fixtures import NAMED_MODELS
from bdd_smc.symbolic import check as symbolic_check
from bdd_smc.symbolic import shortest_counterexample

ROOT = Path(__file__).resolve().parents[1]

GREEN = (0, 0, 1)
YELLOW = (0, 1, 0)
RED = (1, 0, 0)
DARK = (0, 0, 0)
RED_YELLOW = (1, 1, 0)

TRAFFIC_MODELS = ("traffic-safe", "traffic-dark", "traffic-overlap")


def _bad(model, state) -> bool:
    return bool(evaluate(model.bad, dict(zip(model.variables, state, strict=True))))


def _explicit_shortest_failing_length(model) -> int | None:
    """Breadth-first distance from an initial state to Bad, in transitions."""
    width = len(model.variables)
    queue: deque[tuple[tuple[int, ...], int]] = deque()
    seen: set[tuple[int, ...]] = set()
    for code in range(1 << width):
        state = tuple((code >> (width - 1 - index)) & 1 for index in range(width))
        environment = dict(zip(model.variables, state, strict=True))
        if evaluate(model.initial, environment):
            queue.append((state, 0))
            seen.add(state)
    while queue:
        state, distance = queue.popleft()
        if _bad(model, state):
            return distance
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, distance + 1))
    return None


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "bdd_smc", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_safe_traffic_light_passes_and_only_cycles_one_lamp() -> None:
    model = NAMED_MODELS["traffic-safe"]()

    assert model.variables == ("red", "yellow", "green")
    explicit = explicit_check(model)
    symbolic = symbolic_check(model)

    assert explicit.result == "PASS"
    assert symbolic.result == "PASS"
    assert shortest_counterexample(model) is None
    assert _explicit_shortest_failing_length(model) is None
    assert symbolic.reachable_state_count == len(explicit.reachable)
    assert explicit.reachable == {GREEN, YELLOW, RED}
    assert model.successors(GREEN) == (YELLOW,)
    assert model.successors(YELLOW) == (RED,)
    assert model.successors(RED) == (GREEN,)
    for state in explicit.reachable:
        assert not _bad(model, state)


def test_all_lamps_off_fails_on_a_one_step_trace() -> None:
    model = NAMED_MODELS["traffic-dark"]()
    explicit = explicit_check(model)
    symbolic = symbolic_check(model)
    trace = shortest_counterexample(model)

    assert explicit.result == "FAIL"
    assert symbolic.result == "FAIL"
    assert trace == (GREEN, DARK)
    assert _bad(model, DARK)
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)
    assert _explicit_shortest_failing_length(model) == len(trace) - 1
    assert YELLOW in model.successors(GREEN)
    assert DARK in model.successors(GREEN)


def test_red_and_yellow_together_fails_on_a_one_step_trace() -> None:
    model = NAMED_MODELS["traffic-overlap"]()
    explicit = explicit_check(model)
    symbolic = symbolic_check(model)
    trace = shortest_counterexample(model)

    assert explicit.result == "FAIL"
    assert symbolic.result == "FAIL"
    assert trace == (GREEN, RED_YELLOW)
    assert _bad(model, RED_YELLOW)
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)
    assert _explicit_shortest_failing_length(model) == len(trace) - 1
    assert YELLOW in model.successors(GREEN)
    assert RED_YELLOW in model.successors(GREEN)


def test_check_command_selects_each_traffic_model_by_name() -> None:
    listed = _run("list-models")
    assert listed.returncode == 0
    names = listed.stdout.split()
    assert "traffic-safe" in names
    assert "traffic-dark" in names
    assert "traffic-overlap" in names

    safe = _run("check", "traffic-safe", "--engine", "both")
    assert safe.returncode == 0
    assert safe.stdout.splitlines()[0] == "PASS"

    dark = _run("check", "traffic-dark", "--engine", "symbolic")
    assert dark.returncode == 0
    assert "(0, 0, 1) -> (0, 0, 0)" in dark.stdout

    overlap = _run("check", "traffic-overlap", "--engine", "symbolic")
    assert overlap.returncode == 0
    assert "(0, 0, 1) -> (1, 1, 0)" in overlap.stdout


@pytest.mark.parametrize("name", TRAFFIC_MODELS)
def test_bad_holds_exactly_off_the_three_one_hot_assignments(name: str) -> None:
    model = NAMED_MODELS[name]()
    safe = {(1, 0, 0), (0, 1, 0), (0, 0, 1)}
    bad = {(0, 0, 0), (1, 1, 0), (1, 0, 1), (0, 1, 1), (1, 1, 1)}

    for state in safe:
        assert not _bad(model, state)
    for state in bad:
        assert _bad(model, state)


@pytest.mark.parametrize("name", TRAFFIC_MODELS)
def test_cross_check_reports_equal_reachable_sets(name: str) -> None:
    result = cross_check(NAMED_MODELS[name]())

    assert result.report == "Engines agree: YES"
    assert result.reachable_states is not None
