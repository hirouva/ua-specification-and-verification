"""Configurable explicit-search state limit.

Expected verdicts are specification literals. This module does not import OxiDD.
"""

import inspect

from bdd_smc.explicit import check
from bdd_smc.expressions import Const, Not, Var
from bdd_smc.model import GuardedCommand, Model


def _two_state_chain(*, bad) -> Model:
    p = Var("p")
    return Model(
        name="two-state-chain",
        variables=("p",),
        initial=Not(p),
        bad=bad,
        commands=(
            GuardedCommand(name="set-p", guard=Not(p), updates={"p": Const(True)}),
        ),
    )


def test_state_limit_defaults_to_4096() -> None:
    default = inspect.signature(check).parameters["state_limit"].default

    assert default == 4096


def test_limit_one_below_reachable_size_is_skipped() -> None:
    verdict = check(_two_state_chain(bad=Const(False)), state_limit=1)

    assert verdict.result == "SKIPPED_LIMIT"


def test_completed_search_at_the_limit_passes() -> None:
    verdict = check(_two_state_chain(bad=Const(False)), state_limit=2)

    assert verdict.reachable == {(0,), (1,)}
    assert verdict.result == "PASS"


def test_completed_search_at_the_limit_fails() -> None:
    verdict = check(_two_state_chain(bad=Var("p")), state_limit=2)

    assert verdict.reachable == {(0,), (1,)}
    assert verdict.result == "FAIL"


def test_runtime_seconds_is_present_and_non_negative() -> None:
    verdict = check(_two_state_chain(bad=Const(False)), state_limit=2)

    assert verdict.runtime_seconds >= 0


def test_skipped_search_reports_a_non_negative_runtime() -> None:
    verdict = check(_two_state_chain(bad=Const(False)), state_limit=1)

    assert verdict.result == "SKIPPED_LIMIT"
    assert verdict.runtime_seconds >= 0


def test_initial_states_alone_beyond_the_limit_are_skipped() -> None:
    model = Model(
        name="all-initial",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(),
    )

    verdict = check(model, state_limit=3)

    assert verdict.result == "SKIPPED_LIMIT"
