"""Symbolic least-fixed-point safety verdicts.

Expected verdicts and state counts are specification literals. The tests call
the public checker with a model and read the structured result.
"""

from itertools import product

from bdd_smc.expressions import And, Const, Not, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.symbolic import check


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


def test_safe_mutex_passes_with_three_reachable_states() -> None:
    result = check(_safe_mutex())

    assert result.model_name == "mutex-safe"
    assert result.result == "PASS"
    assert result.reachable_state_count == 3
    assert result.iterations == 1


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


def test_unsafe_mutex_fails_with_four_reachable_states() -> None:
    result = check(_unsafe_mutex())

    assert result.model_name == "mutex-unsafe"
    assert result.result == "FAIL"
    assert result.reachable_state_count == 4
    assert result.iterations == 2


def test_false_initial_condition_passes_with_an_empty_reachable_set() -> None:
    model = Model(
        name="vacuous",
        variables=("p", "q"),
        initial=Const(False),
        bad=And(Var("p"), Var("q")),
        commands=(
            GuardedCommand(
                name="enter_both",
                guard=Const(True),
                updates={"p": Const(True), "q": Const(True)},
            ),
        ),
    )

    result = check(model)

    assert result.result == "PASS"
    assert result.reachable_state_count == 0
    assert result.iterations == 0
    assert result.reachable.satisfiable() is False


def _lamp() -> Model:
    return Model(
        name="lamp",
        variables=("on",),
        initial=Not(Var("on")),
        bad=Var("on"),
        commands=(
            GuardedCommand(name="switch", guard=Const(True), updates={"on": Const(True)}),
        ),
    )


def test_lamp_is_not_the_mutex_and_fails_after_one_growth_step() -> None:
    result = check(_lamp())

    assert result.model_name == "lamp"
    assert result.result == "FAIL"
    assert result.reachable_state_count == 2
    assert result.iterations == 1
    assert result.backend == "symbolic"


def test_verdict_follows_the_model_rather_than_its_name() -> None:
    unsafe = _unsafe_mutex()
    misnamed = Model(
        name="mutex-safe",
        variables=unsafe.variables,
        initial=unsafe.initial,
        bad=unsafe.bad,
        commands=unsafe.commands,
    )

    result = check(misnamed)

    assert result.model_name == "mutex-safe"
    assert result.result == "FAIL"


def test_result_records_timings_node_count_and_backend() -> None:
    result = check(_safe_mutex())

    assert result.backend == "symbolic"
    assert result.compile_seconds >= 0
    assert result.fixed_point_seconds >= 0
    assert result.runtime_seconds >= result.compile_seconds
    assert result.runtime_seconds >= result.fixed_point_seconds
    assert result.reachable_bdd_node_count >= 1
    assert result.reachable_state_count == 3


def _current_assignments(result, variables: tuple[str, ...]) -> set[tuple[int, ...]]:
    manager = result.reachable.manager
    found: set[tuple[int, ...]] = set()
    for bits in product((0, 1), repeat=len(variables)):
        point = result.reachable
        for name, bit in zip(variables, bits, strict=True):
            variable = manager.var(name)
            point = point & (variable if bit else ~variable)
        if point.satisfiable():
            found.add(bits)
    return found


def test_reachable_bdd_contains_the_initial_states_and_is_closed() -> None:
    model = _lamp()
    result = check(model)
    reached = _current_assignments(result, model.variables)

    assert result.reachable_state_count == len(reached) == 2
    manager = result.reachable.manager
    initial = ~manager.var("on")
    assert (initial & ~result.reachable).satisfiable() is False
    assert (0,) in reached
    for state in reached:
        assert set(model.successors(state)) <= reached
