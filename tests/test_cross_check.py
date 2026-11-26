"""Cross-check of the explicit and symbolic safety checkers.

Expected reachable tuples are specification literals for the safe mutex, the
same states the explicit checker is already specified to reach.
"""

import pytest

from bdd_smc.cross_check import CrossCheckError, compare, cross_check
from bdd_smc.explicit import Verdict
from bdd_smc.expressions import And, Const, Not, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.symbolic import SymbolicResult
from bdd_smc.symbolic import check as symbolic_check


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


def test_finished_model_agrees_on_the_exact_reachable_set() -> None:
    result = cross_check(_safe_mutex())

    assert result.report == "Engines agree: YES"
    assert result.symbolic.result == "PASS"
    assert result.reachable_states == {(0, 0), (1, 0), (0, 1)}


def test_same_count_and_verdict_with_a_different_set_raises() -> None:
    model = _safe_mutex()
    symbolic = symbolic_check(model)
    explicit = Verdict(
        reachable=frozenset({(0, 0), (1, 0), (1, 1)}),
        result="PASS",
        runtime_seconds=0.0,
    )

    with pytest.raises(CrossCheckError):
        compare(model, explicit, symbolic, state_limit=4096)


def test_verdict_mismatch_raises() -> None:
    model = _safe_mutex()
    symbolic = symbolic_check(model)
    explicit = Verdict(
        reachable=frozenset({(0, 0), (1, 0), (0, 1)}),
        result="FAIL",
        runtime_seconds=0.0,
    )

    with pytest.raises(CrossCheckError):
        compare(model, explicit, symbolic, state_limit=4096)


def test_skipped_limit_keeps_the_symbolic_verdict() -> None:
    result = cross_check(_safe_mutex(), state_limit=1)

    assert result.report == "Cross-check: SKIPPED (explicit state limit exceeded)"
    assert result.symbolic.result == "PASS"
    assert result.reachable_states is None


class _ReachableSetProbe:
    """Any use of the reachable BDD fails the test."""

    def __getattr__(self, name: str):
        raise AssertionError(f"reachable BDD was used via {name}")


def _symbolic_with_probe(result: str, count: int) -> SymbolicResult:
    return SymbolicResult(
        model_name="mutex-safe",
        result=result,
        iterations=0,
        compile_seconds=0.0,
        fixed_point_seconds=0.0,
        runtime_seconds=0.0,
        reachable_bdd_node_count=0,
        reachable_state_count=count,
        backend="symbolic",
        reachable=_ReachableSetProbe(),  # type: ignore[arg-type]
    )


def test_skipped_limit_does_not_enumerate_the_reachable_bdd() -> None:
    explicit = Verdict(
        reachable=frozenset({(0, 0)}),
        result="SKIPPED_LIMIT",
        runtime_seconds=0.0,
    )

    result = compare(
        _safe_mutex(),
        explicit,
        _symbolic_with_probe("FAIL", count=3),
        state_limit=4096,
    )

    assert result.report == "Cross-check: SKIPPED (explicit state limit exceeded)"
    assert result.symbolic.result == "FAIL"


def test_count_above_the_state_limit_raises_without_enumerating() -> None:
    explicit = Verdict(
        reachable=frozenset({(0, 0)}),
        result="PASS",
        runtime_seconds=0.0,
    )

    with pytest.raises(CrossCheckError):
        compare(
            _safe_mutex(),
            explicit,
            _symbolic_with_probe("PASS", count=50),
            state_limit=10,
        )
