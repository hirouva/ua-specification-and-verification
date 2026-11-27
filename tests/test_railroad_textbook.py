"""Textbook railroad crossing, checked through the public model seam.

Decoded tuples, labeled moves, verdicts, and the shortest counterexample come
from the registered guarded-command model. Expected rows are the Figure 2.16
transcription, not a recomputation of the guards.
"""

from __future__ import annotations

from collections import deque

from bdd_smc.explicit import check as explicit_check
from bdd_smc.expressions import evaluate
from bdd_smc.fixtures import NAMED_MODELS
from bdd_smc.model import Model
from bdd_smc.symbolic import check as symbolic_check
from bdd_smc.symbolic import shortest_counterexample

Tuple = tuple[str, int, str]

FIGURE_STATES: frozenset[Tuple] = frozenset(
    {
        ("far", 0, "up"),
        ("near", 1, "up"),
        ("near", 2, "down"),
        ("in", 1, "up"),
        ("in", 2, "down"),
        ("far", 1, "up"),
        ("far", 2, "down"),
        ("far", 3, "down"),
        ("near", 3, "down"),
        ("in", 3, "down"),
        ("near", 0, "up"),
        ("in", 0, "up"),
    }
)

FIGURE_MOVES: frozenset[tuple[Tuple, str, Tuple]] = frozenset(
    {
        (("far", 0, "up"), "approach", ("near", 1, "up")),
        (("near", 1, "up"), "lower", ("near", 2, "down")),
        (("near", 1, "up"), "enter", ("in", 1, "up")),
        (("near", 2, "down"), "enter", ("in", 2, "down")),
        (("in", 1, "up"), "lower", ("in", 2, "down")),
        (("in", 1, "up"), "exit", ("far", 1, "up")),
        (("in", 2, "down"), "exit", ("far", 3, "down")),
        (("far", 1, "up"), "approach", ("near", 1, "up")),
        (("far", 1, "up"), "lower", ("far", 2, "down")),
        (("far", 2, "down"), "approach", ("near", 2, "down")),
        (("far", 3, "down"), "raise", ("far", 0, "up")),
        (("far", 3, "down"), "approach", ("near", 3, "down")),
        (("near", 3, "down"), "enter", ("in", 3, "down")),
        (("near", 3, "down"), "raise", ("near", 0, "up")),
        (("in", 3, "down"), "exit", ("far", 3, "down")),
        (("near", 0, "up"), "enter", ("in", 0, "up")),
        (("in", 0, "up"), "exit", ("far", 0, "up")),
    }
)


def _model() -> Model:
    return NAMED_MODELS["railroad-textbook"]()


def _decode(state: tuple[int, ...]) -> Tuple:
    train_b0, train_b1, ctl_b0, ctl_b1, gate_up = state
    train = {(0, 0): "far", (0, 1): "near", (1, 0): "in", (1, 1): "11"}[(train_b0, train_b1)]
    controller = {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 3}[(ctl_b0, ctl_b1)]
    gate = "up" if gate_up else "down"
    return (train, controller, gate)


def _action(command_name: str) -> str:
    action, _source = command_name.split("_", 1)
    return action


def _labeled_moves(model: Model, state: tuple[int, ...]) -> tuple[tuple[str, tuple[int, ...]], ...]:
    environment = dict(zip(model.variables, state, strict=True))
    moves: list[tuple[str, tuple[int, ...]]] = []
    for command in model.commands:
        if not evaluate(command.guard, environment):
            continue
        nxt = dict(environment)
        for name, expr in command.updates.items():
            nxt[name] = evaluate(expr, environment)
        moves.append((_action(command.name), tuple(nxt[name] for name in model.variables)))
    return tuple(moves)


def _reachable_graph(
    model: Model,
) -> tuple[frozenset[Tuple], frozenset[tuple[Tuple, str, Tuple]]]:
    verdict = explicit_check(model)
    states = frozenset(_decode(state) for state in verdict.reachable)
    moves: set[tuple[Tuple, str, Tuple]] = set()
    for state in verdict.reachable:
        for action, nxt in _labeled_moves(model, state):
            moves.add((_decode(state), action, _decode(nxt)))
    return states, frozenset(moves)


def _bfs_shortest_length(model: Model) -> int | None:
    """Independent distance through the model's successor relation."""
    queue: deque[tuple[tuple[int, ...], int]] = deque()
    seen: set[tuple[int, ...]] = set()
    for state in explicit_check(model).reachable:
        environment = dict(zip(model.variables, state, strict=True))
        if evaluate(model.initial, environment):
            queue.append((state, 0))
            seen.add(state)
    while queue:
        state, distance = queue.popleft()
        environment = dict(zip(model.variables, state, strict=True))
        if evaluate(model.bad, environment):
            return distance
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, distance + 1))
    return None


def test_reachable_decoded_states_are_the_twelve_transcribed_tuples() -> None:
    states, _moves = _reachable_graph(_model())

    assert states == FIGURE_STATES
    assert ("11", 0, "up") not in states
    assert all(train != "11" for train, _controller, _gate in states)
    assert ("in", 1, "up") in states
    assert ("in", 0, "up") in states


def test_reachable_moves_are_the_seventeen_transcribed_rows() -> None:
    _states, moves = _reachable_graph(_model())

    assert moves == FIGURE_MOVES
    assert len(moves) == 17


def test_both_engines_fail_on_the_published_shortest_prefix() -> None:
    model = _model()
    trace = shortest_counterexample(model)

    assert explicit_check(model).result == "FAIL"
    assert symbolic_check(model).result == "FAIL"
    assert _bfs_shortest_length(model) == 2
    assert trace is not None
    assert len(trace) - 1 == 2
    assert tuple(_decode(state) for state in trace) == (
        ("far", 0, "up"),
        ("near", 1, "up"),
        ("in", 1, "up"),
    )
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)
