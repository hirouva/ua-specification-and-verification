"""Shortest symbolic counterexample on a guarded-command model.

The oracle for a step is ``Model.successors``. Expected lengths are literals.
"""

from bdd_smc.expressions import And, Const, Not, Var, evaluate
from bdd_smc.fixtures import mutex_safe, mutex_unsafe
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.symbolic import shortest_counterexample


def _holds(model, predicate, state) -> bool:
    environment = dict(zip(model.variables, state, strict=True))
    return bool(evaluate(predicate, environment))


def test_unsafe_mutex_returns_a_two_transition_trace() -> None:
    model = mutex_unsafe()
    trace = shortest_counterexample(model)

    assert trace is not None
    assert len(trace) == 3
    assert trace[0] == (0, 0)
    assert trace[-1] == (1, 1)
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)
    assert _holds(model, model.initial, trace[0])
    assert _holds(model, model.bad, trace[-1])


def test_safe_mutex_returns_no_trace() -> None:
    assert shortest_counterexample(mutex_safe()) is None


def test_empty_initial_returns_no_trace() -> None:
    model = Model(
        name="empty-initial",
        variables=("x",),
        initial=Const(False),
        bad=Var("x"),
        commands=(
            GuardedCommand(name="set_x", guard=Const(True), updates={"x": Const(True)}),
        ),
    )
    assert shortest_counterexample(model) is None


def test_bad_initial_state_is_a_one_state_trace() -> None:
    model = Model(
        name="already-bad",
        variables=("x",),
        initial=Var("x"),
        bad=Var("x"),
        commands=(
            GuardedCommand(name="clear_x", guard=Var("x"), updates={"x": Const(False)}),
        ),
    )
    trace = shortest_counterexample(model)

    assert trace == ((1,),)
    assert _holds(model, model.initial, trace[0])
    assert _holds(model, model.bad, trace[0])


def test_generic_model_prefers_the_one_transition_path() -> None:
    """A direct step to Bad is shorter than a three-step detour."""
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
    trace = shortest_counterexample(model)

    assert trace is not None
    assert len(trace) == 2
    assert _holds(model, model.initial, trace[0])
    assert _holds(model, model.bad, trace[-1])
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)
