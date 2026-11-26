"""Mutex safety verdicts from the explicit checker.

Expected tuples are specification literals. This module does not import OxiDD
and does not reimplement the search to build expectations.
"""

from bdd_smc.explicit import check
from bdd_smc.expressions import And, Const, Not, Var
from bdd_smc.model import GuardedCommand, Model


def _safe_mutex() -> Model:
    p = Var("p")
    q = Var("q")
    return Model(
        name="mutex-safe",
        variables=("p", "q"),
        initial=And(Not(p), Not(q)),
        bad=And(p, q),
        commands=(
            GuardedCommand(name="enter_p", guard=And(Not(p), Not(q)), updates={"p": Const(True)}),
            GuardedCommand(name="exit_p", guard=And(p, Not(q)), updates={"p": Const(False)}),
            GuardedCommand(name="enter_q", guard=And(Not(p), Not(q)), updates={"q": Const(True)}),
            GuardedCommand(name="exit_q", guard=And(Not(p), q), updates={"q": Const(False)}),
        ),
    )


def test_safe_mutex_reaches_three_states_and_passes() -> None:
    verdict = check(_safe_mutex())

    assert verdict.reachable == {(0, 0), (1, 0), (0, 1)}
    assert verdict.result == "PASS"


def test_both_critical_is_unreachable_in_the_safe_mutex() -> None:
    verdict = check(_safe_mutex())

    assert (1, 1) not in verdict.reachable


def _unsafe_mutex() -> Model:
    safe = _safe_mutex()
    return Model(
        name="mutex-unsafe",
        variables=safe.variables,
        initial=safe.initial,
        bad=safe.bad,
        commands=safe.commands
        + (
            GuardedCommand(
                name="buggy_enter_q",
                guard=And(Var("p"), Not(Var("q"))),
                updates={"q": Const(True)},
            ),
        ),
    )


def test_unsafe_mutex_reaches_every_state_and_fails() -> None:
    verdict = check(_unsafe_mutex())

    assert verdict.reachable == {(0, 0), (1, 0), (0, 1), (1, 1)}
    assert verdict.result == "FAIL"


def test_false_initial_predicate_reaches_nothing_and_passes() -> None:
    model = Model(
        name="vacuous",
        variables=("p", "q"),
        initial=Const(False),
        bad=And(Var("p"), Var("q")),
        commands=(
            GuardedCommand(
                name="enter_p",
                guard=Const(True),
                updates={"p": Const(True), "q": Const(True)},
            ),
        ),
    )

    verdict = check(model)

    assert verdict.reachable == set()
    assert verdict.result == "PASS"


def test_reachable_set_contains_every_initial_state_and_is_closed() -> None:
    model = Model(
        name="two-initial",
        variables=("p", "q"),
        initial=Not(Var("p")),
        bad=Const(False),
        commands=(
            GuardedCommand(name="set-p", guard=Const(True), updates={"p": Const(True)}),
        ),
    )

    verdict = check(model)

    assert (0, 0) in verdict.reachable
    assert (0, 1) in verdict.reachable
    for state in verdict.reachable:
        assert set(model.successors(state)) <= verdict.reachable
