"""Independent (plant state, monitor state) oracle for compiled products.

Expected pairs come from the plant successor rule and the monitor table.
The oracle never calls the product builder.
"""

from __future__ import annotations

from collections import deque
from itertools import product as bit_product

import pytest

from bdd_smc.cross_check import cross_check
from bdd_smc.expressions import And, Const, Expr, Not, Or, Var, evaluate
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.monitor import FiniteMonitor, MonitorError, step
from bdd_smc.monitor_product import ProductResult, build_monitored_product


def _all_of(parts: list[Expr]) -> Expr:
    if not parts:
        return Const(True)
    acc = parts[0]
    for part in parts[1:]:
        acc = And(acc, part)
    return acc


def _any_of(parts: list[Expr]) -> Expr:
    if not parts:
        return Const(False)
    acc = parts[0]
    for part in parts[1:]:
        acc = Or(acc, part)
    return acc


def _equals(variables: tuple[str, ...], bits: tuple[int, ...]) -> Expr:
    parts: list[Expr] = []
    for name, bit in zip(variables, bits, strict=True):
        parts.append(Var(name) if bit else Not(Var(name)))
    return _all_of(parts)


def _assignments(variables: tuple[str, ...]) -> tuple[tuple[int, ...], ...]:
    return tuple(bit_product((0, 1), repeat=len(variables)))


def _observe(monitor: FiniteMonitor, plant: Model, state: tuple[int, ...]) -> tuple[int, ...]:
    environment = dict(zip(plant.variables, state, strict=True))
    return tuple(evaluate(expr, environment) for _, expr in monitor.observations)


def independent_reachable_pairs(
    plant: Model, monitor: FiniteMonitor
) -> set[tuple[tuple[int, ...], str]]:
    """Reachable pairs from the plant and the monitor table alone."""
    initials: list[tuple[tuple[int, ...], str]] = []
    for state in _assignments(plant.variables):
        environment = dict(zip(plant.variables, state, strict=True))
        if not evaluate(plant.initial, environment):
            continue
        observed = _observe(monitor, plant, state)
        initials.append((state, step(monitor, monitor.initial_state, observed)))

    seen: set[tuple[tuple[int, ...], str]] = set(initials)
    queue: deque[tuple[tuple[int, ...], str]] = deque(initials)
    while queue:
        state, monitor_state = queue.popleft()
        for nxt in plant.successors(state):
            observed = _observe(monitor, plant, nxt)
            pair = (nxt, step(monitor, monitor_state, observed))
            if pair not in seen:
                seen.add(pair)
                queue.append(pair)
    return seen


def _assert_oracle_agrees(plant: Model, monitor: FiniteMonitor) -> ProductResult:
    expected = independent_reachable_pairs(plant, monitor)
    result = build_monitored_product(plant, monitor)
    width = len(plant.variables)
    codes = {code: name for name, code in result.monitor_state_codes.items()}
    model = result.model
    initials = [
        state
        for state in _assignments(model.variables)
        if evaluate(model.initial, dict(zip(model.variables, state, strict=True)))
    ]
    seen = set(initials)
    queue: deque[tuple[int, ...]] = deque(initials)
    while queue:
        state = queue.popleft()
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)

    decoded: set[tuple[tuple[int, ...], str]] = set()
    for state in seen:
        plant_state = state[:width]
        code = state[width:]
        assert code in codes
        monitor_state = codes[code]
        decoded.add((plant_state, monitor_state))
        environment = dict(zip(model.variables, state, strict=True))
        plant_environment = dict(zip(plant.variables, plant_state, strict=True))
        plant_bad = evaluate(plant.bad, plant_environment) == 1
        monitor_bad = monitor_state in monitor.bad_states
        assert evaluate(model.bad, environment) == (1 if plant_bad or monitor_bad else 0)
    assert decoded == expected
    return result


def _assert_engines_agree(model: Model) -> None:
    """The explicit search and the BDD reachable set name the same states."""
    compared = cross_check(model)
    assert compared.report == "Engines agree: YES"
    assert compared.reachable_states is not None
    assert compared.symbolic.reachable_state_count == len(compared.reachable_states)


def _traffic_monitor(plant_variables: tuple[str, ...] = ("g", "y", "r")) -> FiniteMonitor:
    states = ("NO_PREVIOUS_YELLOW", "PREVIOUS_YELLOW", "BAD")
    observations = (("red", Var("r")), ("yellow", Var("y")))

    def nxt(state: str, bits: tuple[int, ...]) -> str:
        red, yellow = bits
        if state == "BAD":
            return "BAD"
        if red == 1 and state != "PREVIOUS_YELLOW":
            return "BAD"
        if yellow == 1:
            return "PREVIOUS_YELLOW"
        return "NO_PREVIOUS_YELLOW"

    transitions = tuple(
        ((state, bits), nxt(state, bits))
        for state in states
        for bits in bit_product((0, 1), repeat=2)
    )
    return FiniteMonitor(
        name="hist",
        states=states,
        initial_state="NO_PREVIOUS_YELLOW",
        observations=observations,
        transitions=transitions,
        bad_states=frozenset({"BAD"}),
        plant_variables=plant_variables,
    )


def _lamp(bits: tuple[int, int, int]) -> Expr:
    return _equals(("g", "y", "r"), bits)


def _set_lamp(bits: tuple[int, int, int]) -> dict[str, Expr]:
    return {
        "g": Const(bool(bits[0])),
        "y": Const(bool(bits[1])),
        "r": Const(bool(bits[2])),
    }


_GREEN = (1, 0, 0)
_YELLOW = (0, 1, 0)
_RED = (0, 0, 1)


def _cycle_commands() -> tuple[GuardedCommand, ...]:
    return (
        GuardedCommand("to_yellow", _lamp(_GREEN), _set_lamp(_YELLOW)),
        GuardedCommand("to_red", _lamp(_YELLOW), _set_lamp(_RED)),
        GuardedCommand("to_green", _lamp(_RED), _set_lamp(_GREEN)),
    )


def _plant(
    name: str,
    variables: tuple[str, ...],
    initial: Expr,
    bad: Expr,
    commands: tuple[GuardedCommand, ...] = (),
) -> Model:
    return Model(name=name, variables=variables, initial=initial, bad=bad, commands=commands)


def test_product_exposes_model_plant_names_monitor_bits_and_codes() -> None:
    plant = _plant("cycle", ("g", "y", "r"), _lamp(_GREEN), Const(False), _cycle_commands())
    result = build_monitored_product(plant, _traffic_monitor())

    assert isinstance(result, ProductResult)
    assert isinstance(result.model, Model)
    assert result.plant_variables == ("g", "y", "r")
    assert result.monitor_variables == ("hist_b0", "hist_b1")
    assert result.model.variables == ("g", "y", "r", "hist_b0", "hist_b1")
    assert result.monitor_state_codes["NO_PREVIOUS_YELLOW"] == (0, 0)
    assert result.monitor_state_codes["PREVIOUS_YELLOW"] == (1, 0)
    assert result.monitor_state_codes["BAD"] == (0, 1)
    assert (1, 1) not in set(result.monitor_state_codes.values())


def test_one_monitor_state_uses_one_bit() -> None:
    monitor = FiniteMonitor(
        name="solo",
        states=("only",),
        initial_state="only",
        observations=(("x", Var("x")),),
        transitions=((("only", (0,)), "only"), (("only", (1,)), "only")),
        bad_states=frozenset(),
        plant_variables=("x",),
    )
    plant = _plant("hold", ("x",), Var("x"), Const(False))
    result = build_monitored_product(plant, monitor)

    assert result.monitor_variables == ("solo_b0",)
    assert result.monitor_state_codes["only"] == (0,)
    assert result.model.variables == ("x", "solo_b0")


def test_legal_traffic_cycle_agrees_with_the_oracle() -> None:
    plant = _plant("cycle", ("g", "y", "r"), _lamp(_GREEN), Const(False), _cycle_commands())
    result = _assert_oracle_agrees(plant, _traffic_monitor())
    decoded = independent_reachable_pairs(plant, _traffic_monitor())

    assert (_GREEN, "NO_PREVIOUS_YELLOW") in decoded
    assert (_YELLOW, "PREVIOUS_YELLOW") in decoded
    assert (_RED, "NO_PREVIOUS_YELLOW") in decoded
    assert all(monitor_state != "BAD" for _, monitor_state in decoded)
    assert "hist_b0" in result.model.variables


def test_green_to_red_shortcut_agrees_and_reaches_bad() -> None:
    commands = _cycle_commands() + (
        GuardedCommand("shortcut", _lamp(_GREEN), _set_lamp(_RED)),
    )
    plant = _plant("shortcut", ("g", "y", "r"), _lamp(_GREEN), Const(False), commands)
    _assert_oracle_agrees(plant, _traffic_monitor())
    decoded = independent_reachable_pairs(plant, _traffic_monitor())

    assert (_RED, "BAD") in decoded
    assert (_YELLOW, "PREVIOUS_YELLOW") in decoded


def test_initially_red_consumes_the_first_observation_once() -> None:
    plant = _plant("initial-red", ("g", "y", "r"), _lamp(_RED), Const(False), _cycle_commands())
    result = _assert_oracle_agrees(plant, _traffic_monitor())
    width = len(plant.variables)
    codes = {code: name for name, code in result.monitor_state_codes.items()}
    initial_states = [
        state
        for state in _assignments(result.model.variables)
        if evaluate(result.model.initial, dict(zip(result.model.variables, state, strict=True)))
    ]

    assert initial_states
    assert {codes[state[width:]] for state in initial_states} == {"BAD"}
    assert (_RED, "NO_PREVIOUS_YELLOW") not in independent_reachable_pairs(
        plant, _traffic_monitor()
    )


def test_empty_plant_initial_set_yields_an_empty_product_initial_set() -> None:
    plant = _plant("empty", ("g", "y", "r"), Const(False), Const(False), _cycle_commands())
    result = _assert_oracle_agrees(plant, _traffic_monitor())
    initials = [
        state
        for state in _assignments(result.model.variables)
        if evaluate(result.model.initial, dict(zip(result.model.variables, state, strict=True)))
    ]

    assert initials == []
    assert independent_reachable_pairs(plant, _traffic_monitor()) == set()


def test_several_initials_only_the_red_one_violates() -> None:
    initial = Or(_lamp(_GREEN), _lamp(_RED))
    plant = _plant("mixed", ("g", "y", "r"), initial, Const(False), _cycle_commands())
    result = _assert_oracle_agrees(plant, _traffic_monitor())
    width = 3
    codes = {code: name for name, code in result.monitor_state_codes.items()}
    initial_pairs = {
        (state[:width], codes[state[width:]])
        for state in _assignments(result.model.variables)
        if evaluate(result.model.initial, dict(zip(result.model.variables, state, strict=True)))
    }

    assert (_GREEN, "NO_PREVIOUS_YELLOW") in initial_pairs
    assert (_RED, "BAD") in initial_pairs
    assert (_YELLOW, "PREVIOUS_YELLOW") not in initial_pairs


def test_nondeterministic_branch_keeps_both_successors() -> None:
    commands = (
        GuardedCommand("to_yellow", _lamp(_GREEN), _set_lamp(_YELLOW)),
        GuardedCommand("to_red", _lamp(_GREEN), _set_lamp(_RED)),
    )
    plant = _plant("branch", ("g", "y", "r"), _lamp(_GREEN), Const(False), commands)
    result = _assert_oracle_agrees(plant, _traffic_monitor())
    initial = next(
        state
        for state in _assignments(result.model.variables)
        if evaluate(result.model.initial, dict(zip(result.model.variables, state, strict=True)))
    )
    plant_successors = {nxt[:3] for nxt in result.model.successors(initial)}

    assert plant_successors == {_YELLOW, _RED}
    assert len(result.model.successors(initial)) == 2
    _assert_engines_agree(result.model)


def test_simultaneous_swap_is_observed_after_both_assignments() -> None:
    variables = ("a", "b")
    monitor = FiniteMonitor(
        name="swapm",
        states=("ok", "saw"),
        initial_state="ok",
        observations=(("high_a", Var("a")),),
        transitions=(
            (("ok", (0,)), "ok"),
            (("ok", (1,)), "saw"),
            (("saw", (0,)), "saw"),
            (("saw", (1,)), "saw"),
        ),
        bad_states=frozenset(),
        plant_variables=variables,
    )
    command = GuardedCommand(
        "swap",
        Const(True),
        {"a": Var("b"), "b": Var("a")},
    )
    plant = _plant("swap", variables, _equals(variables, (0, 1)), Const(False), (command,))
    result = _assert_oracle_agrees(plant, monitor)
    initial = (0, 1, 0)  # a, b, swapm_b0; ok is code 0
    assert evaluate(result.model.initial, dict(zip(result.model.variables, initial, strict=True)))
    assert result.model.successors(initial) == ((1, 0, 1),)
    _assert_engines_agree(result.model)


def test_partial_update_keeps_an_unmentioned_variable() -> None:
    variables = ("a", "b")
    monitor = FiniteMonitor(
        name="frame",
        states=("kept", "lost"),
        initial_state="kept",
        observations=(("bee", Var("b")),),
        transitions=(
            (("kept", (0,)), "lost"),
            (("kept", (1,)), "kept"),
            (("lost", (0,)), "lost"),
            (("lost", (1,)), "lost"),
        ),
        bad_states=frozenset({"lost"}),
        plant_variables=variables,
    )
    command = GuardedCommand("set_a", Const(True), {"a": Const(True)})
    plant = _plant("partial", variables, _equals(variables, (0, 1)), Const(False), (command,))
    result = _assert_oracle_agrees(plant, monitor)

    assert result.model.successors((0, 1, 0)) == ((1, 1, 0),)
    _assert_engines_agree(result.model)


def test_stutter_observes_the_repeated_state() -> None:
    monitor = FiniteMonitor(
        name="stut",
        states=("fresh", "once", "bad"),
        initial_state="fresh",
        observations=(("x", Var("x")),),
        transitions=tuple(
            ((state, bits), nxt)
            for state, bits, nxt in (
                ("fresh", (0,), "fresh"),
                ("fresh", (1,), "once"),
                ("once", (0,), "once"),
                ("once", (1,), "bad"),
                ("bad", (0,), "bad"),
                ("bad", (1,), "bad"),
            )
        ),
        bad_states=frozenset({"bad"}),
        plant_variables=("x",),
    )
    plant = _plant("idle", ("x",), Var("x"), Const(False))
    result = _assert_oracle_agrees(plant, monitor)
    # fresh=00, once=10, bad=01. Initial x=1 is already once.
    assert result.model.successors((1, 1, 0)) == ((1, 0, 1),)
    _assert_engines_agree(result.model)


def test_plant_with_no_commands_stutters() -> None:
    monitor = FiniteMonitor(
        name="still",
        states=("ok",),
        initial_state="ok",
        observations=(("x", Var("x")),),
        transitions=((("ok", (0,)), "ok"), (("ok", (1,)), "ok")),
        bad_states=frozenset(),
        plant_variables=("x",),
    )
    plant = _plant("frozen", ("x",), Not(Var("x")), Const(False))
    result = _assert_oracle_agrees(plant, monitor)

    assert result.model.successors((0, 0)) == ((0, 0),)
    assert independent_reachable_pairs(plant, monitor) == {((0,), "ok")}
    _assert_engines_agree(result.model)


def test_plant_bad_holds_while_the_monitor_stays_out_of_its_bad_set() -> None:
    monitor = FiniteMonitor(
        name="calm",
        states=("ok", "other"),
        initial_state="ok",
        observations=(("x", Var("x")),),
        transitions=(
            (("ok", (0,)), "ok"),
            (("ok", (1,)), "ok"),
            (("other", (0,)), "other"),
            (("other", (1,)), "other"),
        ),
        bad_states=frozenset({"other"}),
        plant_variables=("x",),
    )
    plant = _plant("marked", ("x",), Var("x"), Var("x"))
    result = _assert_oracle_agrees(plant, monitor)
    environment = dict(zip(result.model.variables, (1, 0), strict=True))

    assert evaluate(result.model.bad, environment) == 1
    assert "ok" not in monitor.bad_states
    assert independent_reachable_pairs(plant, monitor) == {((1,), "ok")}
    _assert_engines_agree(result.model)


def test_unused_two_bit_code_for_three_states_is_unreachable() -> None:
    plant = _plant("cycle", ("g", "y", "r"), _lamp(_GREEN), Const(False), _cycle_commands())
    result = _assert_oracle_agrees(plant, _traffic_monitor())
    reachable_codes = set()
    seen = {
        state
        for state in _assignments(result.model.variables)
        if evaluate(result.model.initial, dict(zip(result.model.variables, state, strict=True)))
    }
    queue: deque[tuple[int, ...]] = deque(seen)
    while queue:
        state = queue.popleft()
        reachable_codes.add(state[3:])
        for nxt in result.model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)

    assert (1, 1) not in reachable_codes
    assert reachable_codes <= {(0, 0), (1, 0)}
    _assert_engines_agree(result.model)


def test_two_monitors_with_different_state_counts_agree() -> None:
    two = FiniteMonitor(
        name="two",
        states=("a", "b"),
        initial_state="a",
        observations=(("x", Var("x")),),
        transitions=(
            (("a", (0,)), "a"),
            (("a", (1,)), "b"),
            (("b", (0,)), "b"),
            (("b", (1,)), "b"),
        ),
        bad_states=frozenset({"b"}),
        plant_variables=("x",),
    )
    three_states = ("a", "b", "c")
    three = FiniteMonitor(
        name="three",
        states=three_states,
        initial_state="a",
        observations=(("x", Var("x")),),
        transitions=tuple(
            ((state, bits), "b" if bits == (1,) and state == "a" else state)
            for state in three_states
            for bits in ((0,), (1,))
        ),
        bad_states=frozenset({"c"}),
        plant_variables=("x",),
    )
    plant = _plant(
        "count",
        ("x",),
        Const(True),
        Const(False),
        (GuardedCommand("on", Not(Var("x")), {"x": Const(True)}),),
    )

    two_result = _assert_oracle_agrees(plant, two)
    three_result = _assert_oracle_agrees(plant, three)

    assert two_result.monitor_variables == ("two_b0",)
    assert three_result.monitor_variables == ("three_b0", "three_b1")
    assert len(two.states) != len(three.states)
    _assert_engines_agree(two_result.model)
    _assert_engines_agree(three_result.model)


def test_colliding_monitor_bit_name_is_rejected() -> None:
    monitor = FiniteMonitor(
        name="x",
        states=("ok",),
        initial_state="ok",
        observations=(("flag", Var("x")),),
        transitions=((("ok", (0,)), "ok"), (("ok", (1,)), "ok")),
        bad_states=frozenset(),
        plant_variables=("x",),
    )
    plant = _plant(
        "clash",
        ("x", "x_b0"),
        Const(False),
        Const(False),
    )

    with pytest.raises(MonitorError, match="x_b0"):
        build_monitored_product(plant, monitor)


def test_oracle_helper_does_not_build_a_product() -> None:
    plant = _plant("cycle", ("g", "y", "r"), _lamp(_GREEN), Const(False), _cycle_commands())
    pairs = independent_reachable_pairs(plant, _traffic_monitor())

    assert (_GREEN, "NO_PREVIOUS_YELLOW") in pairs
    assert (_RED, "BAD") not in pairs
