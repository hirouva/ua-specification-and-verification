"""Project-defined railroad correction, checked through the public model seam.

The corrected model keeps the textbook encoding, initial state, and bad
predicate, and drops three transcribed transitions. Expected tuples are the
published Figure 2.16 rows, not a recomputation of the guards.
"""

from __future__ import annotations

from bdd_smc.explicit import check as explicit_check
from bdd_smc.fixtures import NAMED_MODELS
from bdd_smc.model import Model
from bdd_smc.symbolic import check as symbolic_check
from bdd_smc.symbolic import shortest_counterexample

Tuple = tuple[str, int, str]

# Five-bit codes from the milestone encoding: far=00, near=01, in=10;
# controller 0=00, 1=01, 2=10, 3=11; gate_up 1=up.
_TRAIN = {"far": (0, 0), "near": (0, 1), "in": (1, 0), "11": (1, 1)}
_CONTROLLER = {0: (0, 0), 1: (0, 1), 2: (1, 0), 3: (1, 1)}

SAFE_CYCLE: tuple[Tuple, ...] = (
    ("far", 0, "up"),
    ("near", 1, "up"),
    ("near", 2, "down"),
    ("in", 2, "down"),
    ("far", 3, "down"),
    ("far", 0, "up"),
)

REMOVED: frozenset[tuple[Tuple, Tuple]] = frozenset(
    {
        (("near", 1, "up"), ("in", 1, "up")),
        (("near", 3, "down"), ("near", 0, "up")),
        (("near", 0, "up"), ("in", 0, "up")),
    }
)

TRANSCRIBED: frozenset[tuple[Tuple, Tuple]] = frozenset(
    {
        (("far", 0, "up"), ("near", 1, "up")),
        (("near", 1, "up"), ("near", 2, "down")),
        (("near", 1, "up"), ("in", 1, "up")),
        (("near", 2, "down"), ("in", 2, "down")),
        (("in", 1, "up"), ("in", 2, "down")),
        (("in", 1, "up"), ("far", 1, "up")),
        (("in", 2, "down"), ("far", 3, "down")),
        (("far", 1, "up"), ("near", 1, "up")),
        (("far", 1, "up"), ("far", 2, "down")),
        (("far", 2, "down"), ("near", 2, "down")),
        (("far", 3, "down"), ("far", 0, "up")),
        (("far", 3, "down"), ("near", 3, "down")),
        (("near", 3, "down"), ("in", 3, "down")),
        (("near", 3, "down"), ("near", 0, "up")),
        (("in", 3, "down"), ("far", 3, "down")),
        (("near", 0, "up"), ("in", 0, "up")),
        (("in", 0, "up"), ("far", 0, "up")),
    }
)


def _model() -> Model:
    return NAMED_MODELS["railroad-corrected"]()


def _encode(state: Tuple) -> tuple[int, ...]:
    train, controller, gate = state
    train_b0, train_b1 = _TRAIN[train]
    ctl_b0, ctl_b1 = _CONTROLLER[controller]
    gate_up = 1 if gate == "up" else 0
    return (train_b0, train_b1, ctl_b0, ctl_b1, gate_up)


def _decode(state: tuple[int, ...]) -> Tuple:
    train_b0, train_b1, ctl_b0, ctl_b1, gate_up = state
    train = {(0, 0): "far", (0, 1): "near", (1, 0): "in", (1, 1): "11"}[
        (train_b0, train_b1)
    ]
    controller = {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 3}[(ctl_b0, ctl_b1)]
    gate = "up" if gate_up else "down"
    return (train, controller, gate)


def test_safe_cycle_is_reachable_and_both_engines_pass() -> None:
    model = _model()
    verdict = explicit_check(model)
    reachable = {_decode(state) for state in verdict.reachable}

    assert explicit_check(model).result == "PASS"
    assert symbolic_check(model).result == "PASS"
    assert shortest_counterexample(model) is None
    assert all(not (train == "in" and gate == "up") for train, _controller, gate in reachable)
    assert ("11", 0, "up") not in reachable

    encoded = _encode(SAFE_CYCLE[0])
    assert _decode(encoded) in reachable
    for source, target in zip(SAFE_CYCLE, SAFE_CYCLE[1:]):
        assert _encode(target) in model.successors(_encode(source))
        assert target in reachable


def test_only_the_three_named_transitions_are_removed() -> None:
    model = _model()
    reachable_sources = {_decode(state) for state in explicit_check(model).reachable}

    for source, target in REMOVED:
        assert _encode(target) not in model.successors(_encode(source))

    for source, target in TRANSCRIBED - REMOVED:
        if source not in reachable_sources:
            continue
        assert _encode(target) in model.successors(_encode(source))
