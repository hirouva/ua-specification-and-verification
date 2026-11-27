"""Symbolic traces match an independent breadth-first distance.

The oracle lives only in this file. It walks ``Model.successors`` and does
not share code with the symbolic layer-and-preimage reconstruction.
Models stay at or below 16 concrete states.
"""

from __future__ import annotations

from collections import deque
from itertools import product

import pytest

from bdd_smc.expressions import And, Const, Expr, Not, Var, evaluate
from bdd_smc.fixtures import mutex_safe, mutex_unsafe, toggle_n
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.symbolic import shortest_counterexample


def _holds(model: Model, predicate: Expr, state: tuple[int, ...]) -> bool:
    environment = dict(zip(model.variables, state, strict=True))
    return bool(evaluate(predicate, environment))


def _shortest_bfs_distance(model: Model) -> int | None:
    """Fewest transitions from an initial state to a bad state."""
    if 2 ** len(model.variables) > 16:
        raise AssertionError("oracle is bounded to 16 states")
    queue: deque[tuple[tuple[int, ...], int]] = deque()
    seen: set[tuple[int, ...]] = set()
    for bits in product((0, 1), repeat=len(model.variables)):
        state = tuple(bits)
        if _holds(model, model.initial, state):
            queue.append((state, 0))
            seen.add(state)
    while queue:
        state, distance = queue.popleft()
        if _holds(model, model.bad, state):
            return distance
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, distance + 1))
    return None


def _assert_trace_matches_bfs(model: Model) -> None:
    distance = _shortest_bfs_distance(model)
    trace = shortest_counterexample(model)
    if distance is None:
        assert trace is None
        return
    assert trace is not None
    assert len(trace) - 1 == distance
    assert _holds(model, model.initial, trace[0])
    assert _holds(model, model.bad, trace[-1])
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)


def test_unsafe_mutex_trace_matches_bfs_distance() -> None:
    _assert_trace_matches_bfs(mutex_unsafe())


def test_safe_mutex_has_no_bfs_path_and_no_trace() -> None:
    _assert_trace_matches_bfs(mutex_safe())


def test_toggle_three_trace_matches_bfs_distance() -> None:
    model = toggle_n(3)
    assert 2 ** len(model.variables) == 8
    _assert_trace_matches_bfs(model)


def test_bad_initial_trace_has_bfs_distance_zero() -> None:
    model = Model(
        name="already-bad",
        variables=("x",),
        initial=Var("x"),
        bad=Var("x"),
        commands=(
            GuardedCommand(name="clear_x", guard=Var("x"), updates={"x": Const(False)}),
        ),
    )
    _assert_trace_matches_bfs(model)


def test_shortcut_trace_matches_the_shorter_bfs_distance() -> None:
    model = Model(
        name="shortcut",
        variables=("a", "b"),
        initial=And(Not(Var("a")), Not(Var("b"))),
        bad=And(Var("a"), Var("b")),
        commands=(
            GuardedCommand(
                name="jump",
                guard=And(Not(Var("a")), Not(Var("b"))),
                updates={"a": Const(True), "b": Const(True)},
            ),
            GuardedCommand(
                name="to_a",
                guard=And(Not(Var("a")), Not(Var("b"))),
                updates={"a": Const(True)},
            ),
            GuardedCommand(
                name="to_b_only",
                guard=And(Var("a"), Not(Var("b"))),
                updates={"a": Const(False), "b": Const(True)},
            ),
            GuardedCommand(
                name="to_both",
                guard=And(Not(Var("a")), Var("b")),
                updates={"a": Const(True)},
            ),
        ),
    )
    _assert_trace_matches_bfs(model)


def test_oracle_refuses_a_model_above_sixteen_states() -> None:
    model = toggle_n(5)
    assert 2 ** len(model.variables) == 32
    with pytest.raises(AssertionError, match="16 states"):
        _shortest_bfs_distance(model)
