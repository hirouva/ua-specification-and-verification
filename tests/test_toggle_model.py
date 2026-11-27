"""Small toggle model checked by the existing explicit and symbolic checkers.

Expected verdicts and state counts are specification literals for n=2.
"""

import pytest

from bdd_smc.explicit import check
from bdd_smc.expressions import Expr, evaluate
from bdd_smc.fixtures import toggle_n
from bdd_smc.symbolic import check as symbolic_check


def test_toggle_two_explicit_search_fails_with_four_reachable_states() -> None:
    verdict = check(toggle_n(2))

    assert verdict.result == "FAIL"
    assert verdict.reachable == {(0, 0), (1, 0), (0, 1), (1, 1)}


def test_toggle_two_symbolic_search_fails_after_a_completed_fixed_point() -> None:
    result = symbolic_check(toggle_n(2))

    assert result.result == "FAIL"
    assert result.reachable_state_count == 4
    assert result.iterations > 0


def test_toggle_size_below_one_raises_value_error() -> None:
    with pytest.raises(ValueError, match="toggle size must be at least 1"):
        toggle_n(0)
    with pytest.raises(ValueError, match="toggle size must be at least 1"):
        toggle_n(-3)


def test_toggle_shape_is_visible_without_a_search() -> None:
    model = toggle_n(3)
    all_false = {"b_0": 0, "b_1": 0, "b_2": 0}
    one_true = {"b_0": 1, "b_1": 0, "b_2": 0}
    all_true = {"b_0": 1, "b_1": 1, "b_2": 1}

    assert model.variables == ("b_0", "b_1", "b_2")
    assert evaluate(model.initial, all_false) == 1
    assert evaluate(model.initial, one_true) == 0
    assert evaluate(model.bad, all_true) == 1
    assert evaluate(model.bad, one_true) == 0

    assert len(model.commands) == 3
    targets: dict[str, Expr] = {}
    for command in model.commands:
        assert evaluate(command.guard, all_false) == 1
        assert evaluate(command.guard, one_true) == 1
        assert len(command.updates) == 1
        target, update = next(iter(command.updates.items()))
        targets[target] = update
    assert set(targets) == {"b_0", "b_1", "b_2"}
    for name, update in targets.items():
        flipped = dict(all_false)
        flipped[name] = 1
        assert evaluate(update, all_false) == 1
        assert evaluate(update, flipped) == 0
