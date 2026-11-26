"""Small toggle model checked by the existing explicit and symbolic checkers.

Expected verdicts and state counts are specification literals for n=2.
"""

from bdd_smc.explicit import check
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
    assert type(result.iterations) is int
    assert result.iterations >= 0
