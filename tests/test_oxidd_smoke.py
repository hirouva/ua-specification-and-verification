"""Smoke test of the installed OxiDD 0.13.0 BDD API.

Expected results are known Boolean identities (literals), not values
recomputed by repeating the operation under test.
"""

import oxidd.bdd


INNER_NODE_CAPACITY = 1_000_000
APPLY_CACHE_CAPACITY = 1_000_000
THREADS = 1


def _manager() -> oxidd.bdd.BDDManager:
    manager = oxidd.bdd.BDDManager(
        INNER_NODE_CAPACITY, APPLY_CACHE_CAPACITY, THREADS
    )
    manager.add_named_vars(["a", "b", "a_next"])
    return manager


def test_constants_and_operators_match_known_boolean_results() -> None:
    manager = _manager()
    true = manager.true()
    false = manager.false()
    a = manager.var("a")
    b = manager.var("b")

    assert true == manager.true()
    assert false == manager.false()
    assert true != false
    assert true.satisfiable() is True
    assert false.satisfiable() is False

    assert (a & b) == (b & a)
    assert (a & false) == false
    assert (a | false) == a
    assert (a | true) == true
    assert (~false) == true
    assert (~true) == false
    assert (a & ~a) == false
    assert (a & ~a).satisfiable() is False
    assert (a | b).satisfiable() is True
    assert (~a | a).satisfiable() is True


def test_existential_quantification_of_a_from_a_and_b_equals_b() -> None:
    manager = _manager()
    a = manager.var("a")
    b = manager.var("b")

    # The installed API takes a cube: a BDD that is the conjunction of
    # the variables to quantify, not a Python list of names.
    quantified = (a & b).exists(a)

    assert quantified == b
    assert quantified.satisfiable() is True


def test_substitution_replaces_a_next_with_a() -> None:
    manager = _manager()
    a = manager.var("a")
    b = manager.var("b")
    a_next = manager.var("a_next")
    renamed = (a_next & b).substitute(
        a_next.make_substitution([(manager.name_to_var("a_next"), a)])
    )

    assert renamed == (a & b)


def test_one_substitution_can_rename_many_variables() -> None:
    manager = _manager()
    a = manager.var("a")
    b = manager.var("b")
    a_next = manager.var("a_next")
    false = manager.false()

    renamed = (a_next & b).substitute(
        a_next.make_substitution(
            [
                (manager.name_to_var("a_next"), a),
                (manager.name_to_var("b"), false),
            ]
        )
    )

    assert renamed == false
    assert renamed.satisfiable() is False


def test_node_count_is_available_for_a_single_variable() -> None:
    manager = _manager()
    a = manager.var("a")

    # One decision node plus the two terminals.
    assert a.node_count() == 3
