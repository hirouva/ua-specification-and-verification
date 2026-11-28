"""Finite monitor validation and one-step transitions.

Expected next states are literals from the M8 traffic and PIN tables.
"""

import pytest

from bdd_smc.expressions import Var
from bdd_smc.monitor import FiniteMonitor, MonitorError, step

_STATES = ("idle", "bad")
_OBSERVATIONS = (("flag", Var("flag")),)
_TRANSITIONS = (
    (("idle", (0,)), "idle"),
    (("idle", (1,)), "bad"),
    (("bad", (0,)), "bad"),
    (("bad", (1,)), "bad"),
)


def _monitor(**overrides: object) -> FiniteMonitor:
    fields: dict[str, object] = {
        "name": "tiny",
        "states": _STATES,
        "initial_state": "idle",
        "observations": _OBSERVATIONS,
        "transitions": _TRANSITIONS,
        "bad_states": frozenset({"bad"}),
        "plant_variables": ("flag",),
    }
    fields.update(overrides)
    return FiniteMonitor(**fields)  # type: ignore[arg-type]


def test_monitor_error_is_a_value_error() -> None:
    assert issubclass(MonitorError, ValueError)


def test_step_is_the_table_entry_for_the_current_state_and_observation() -> None:
    monitor = _monitor()

    assert monitor.name == "tiny"
    assert monitor.states == ("idle", "bad")
    assert monitor.initial_state == "idle"
    assert monitor.observations == _OBSERVATIONS
    assert monitor.bad_states == frozenset({"bad"})
    assert step(monitor, "idle", (0,)) == "idle"
    assert step(monitor, "idle", (1,)) == "bad"
    assert step(monitor, "idle", (0,)) == "idle"
    assert monitor.transitions[("idle", (0,))] == "idle"


def test_step_does_not_store_a_trace_on_the_monitor() -> None:
    monitor = _monitor()
    table = monitor.transitions

    assert step(monitor, "idle", (1,)) == "bad"
    assert step(monitor, "bad", (0,)) == "bad"
    assert step(monitor, "idle", (0,)) == "idle"
    assert monitor.transitions is table


def test_a_mapping_and_a_pair_iterable_agree_on_the_table_and_one_step() -> None:
    table = {
        ("idle", (0,)): "idle",
        ("idle", (1,)): "bad",
        ("bad", (0,)): "bad",
        ("bad", (1,)): "bad",
    }
    from_pairs = _monitor(transitions=tuple(table.items()))
    from_mapping = _monitor(transitions=table)

    assert dict(from_mapping.transitions) == table
    assert dict(from_pairs.transitions) == table
    assert step(from_mapping, "idle", (0,)) == "idle"
    assert step(from_mapping, "idle", (1,)) == "bad"
    assert step(from_mapping, "bad", (0,)) == step(from_pairs, "bad", (0,))
    assert step(from_mapping, "bad", (1,)) == "bad"


def test_a_repeated_key_in_a_pair_iterable_is_rejected() -> None:
    with pytest.raises(MonitorError, match="two next states for one key"):
        _monitor(
            transitions=_TRANSITIONS + ((("idle", (0,)), "bad"),),
        )


def test_a_finished_monitor_cannot_be_rewritten() -> None:
    monitor = _monitor()

    with pytest.raises(AttributeError):
        monitor.initial_state = "bad"  # type: ignore[misc]
    with pytest.raises(TypeError):
        monitor.transitions[("idle", (0,))] = "bad"  # type: ignore[index]


def test_every_bad_state_stays_inside_the_bad_set() -> None:
    monitor = _monitor()

    for state in monitor.bad_states:
        for bits in ((0,), (1,)):
            assert step(monitor, state, bits) in monitor.bad_states


_ONE_STATE = (
    (("only", (0,)), "only"),
    (("only", (1,)), "only"),
)
_TWO_FLAGS = tuple(
    (("only", bits), "only")
    for bits in ((0, 0), (0, 1), (1, 0), (1, 1))
)


@pytest.mark.parametrize(
    "overrides",
    [
        {
            "states": (),
            "initial_state": "idle",
            "observations": (),
            "transitions": (),
            "bad_states": frozenset(),
            "plant_variables": (),
        },
        {
            "states": ("",),
            "initial_state": "",
            "observations": (),
            "transitions": ((("", ()), ""),),
            "bad_states": frozenset(),
            "plant_variables": (),
        },
        {
            "states": ("only", "only"),
            "initial_state": "only",
            "observations": (("flag", Var("flag")),),
            "transitions": _ONE_STATE,
            "bad_states": frozenset(),
        },
        {
            "states": ("only",),
            "initial_state": "only",
            "observations": (("", Var("flag")),),
            "transitions": _ONE_STATE,
            "bad_states": frozenset(),
        },
        {
            "states": ("only",),
            "initial_state": "only",
            "observations": (("flag", Var("flag")), ("flag", Var("flag"))),
            "transitions": _TWO_FLAGS,
            "bad_states": frozenset(),
        },
        {"initial_state": "missing"},
        {"bad_states": frozenset({"missing"})},
        {"transitions": _TRANSITIONS[:-1]},
        {"transitions": _TRANSITIONS + ((("idle", (0,)), "bad"),)},
        {"transitions": _TRANSITIONS + ((("other", (0,)), "idle"),)},
        {"transitions": ((("idle", (0, 0)), "idle"),) + _TRANSITIONS[1:]},
        {"transitions": ((("idle", (True,)), "idle"),) + _TRANSITIONS[1:]},
        {"transitions": ((("idle", (0,)), "missing"),) + _TRANSITIONS[1:]},
        {"observations": (("flag", Var("other")),)},
        {
            "name": "lamp",
            "states": ("only",),
            "initial_state": "only",
            "observations": (),
            "transitions": ((("only", ()), "only"),),
            "bad_states": frozenset(),
            "plant_variables": ("lamp_b0",),
        },
        {
            "transitions": (
                (("idle", (0,)), "idle"),
                (("idle", (1,)), "bad"),
                (("bad", (0,)), "idle"),
                (("bad", (1,)), "bad"),
            )
        },
    ],
)
def test_malformed_monitor_is_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(MonitorError):
        _monitor(**overrides)


# (red, yellow) -> next, from M8 section 4.1. Red is checked before yellow.
_TRAFFIC = (
    (("NO_PREVIOUS_YELLOW", (0, 0)), "NO_PREVIOUS_YELLOW"),
    (("NO_PREVIOUS_YELLOW", (0, 1)), "PREVIOUS_YELLOW"),
    (("NO_PREVIOUS_YELLOW", (1, 0)), "BAD"),
    (("NO_PREVIOUS_YELLOW", (1, 1)), "BAD"),
    (("PREVIOUS_YELLOW", (0, 0)), "NO_PREVIOUS_YELLOW"),
    (("PREVIOUS_YELLOW", (0, 1)), "PREVIOUS_YELLOW"),
    (("PREVIOUS_YELLOW", (1, 0)), "NO_PREVIOUS_YELLOW"),
    (("PREVIOUS_YELLOW", (1, 1)), "PREVIOUS_YELLOW"),
    (("BAD", (0, 0)), "BAD"),
    (("BAD", (0, 1)), "BAD"),
    (("BAD", (1, 0)), "BAD"),
    (("BAD", (1, 1)), "BAD"),
)


def _traffic() -> FiniteMonitor:
    return FiniteMonitor(
        name="traffic",
        states=("NO_PREVIOUS_YELLOW", "PREVIOUS_YELLOW", "BAD"),
        initial_state="NO_PREVIOUS_YELLOW",
        observations=(("red", Var("red")), ("yellow", Var("yellow"))),
        transitions=_TRAFFIC,
        bad_states=frozenset({"BAD"}),
        plant_variables=("red", "yellow", "green"),
    )


def test_traffic_red_is_bad_unless_the_previous_observation_was_yellow() -> None:
    monitor = _traffic()

    assert monitor.initial_state == "NO_PREVIOUS_YELLOW"
    assert step(monitor, "NO_PREVIOUS_YELLOW", (1, 0)) == "BAD"
    assert step(monitor, "NO_PREVIOUS_YELLOW", (1, 1)) == "BAD"
    assert step(monitor, "PREVIOUS_YELLOW", (1, 0)) == "NO_PREVIOUS_YELLOW"
    assert step(monitor, "PREVIOUS_YELLOW", (1, 1)) == "PREVIOUS_YELLOW"
    assert step(monitor, "NO_PREVIOUS_YELLOW", (0, 1)) == "PREVIOUS_YELLOW"
    assert step(monitor, "PREVIOUS_YELLOW", (0, 1)) == "PREVIOUS_YELLOW"
    assert step(monitor, "NO_PREVIOUS_YELLOW", (0, 0)) == "NO_PREVIOUS_YELLOW"
    assert step(monitor, "PREVIOUS_YELLOW", (0, 0)) == "NO_PREVIOUS_YELLOW"
    for bits in ((0, 0), (0, 1), (1, 0), (1, 1)):
        assert step(monitor, "BAD", bits) == "BAD"


# (pin_ok, withdraw) -> next, from M8 section 5. Withdrawal is checked first.
_PIN = (
    (("NOT_AUTHENTICATED", (0, 0)), "NOT_AUTHENTICATED"),
    (("NOT_AUTHENTICATED", (0, 1)), "BAD"),
    (("NOT_AUTHENTICATED", (1, 0)), "AUTHENTICATED"),
    (("NOT_AUTHENTICATED", (1, 1)), "BAD"),
    (("AUTHENTICATED", (0, 0)), "AUTHENTICATED"),
    (("AUTHENTICATED", (0, 1)), "AUTHENTICATED"),
    (("AUTHENTICATED", (1, 0)), "AUTHENTICATED"),
    (("AUTHENTICATED", (1, 1)), "AUTHENTICATED"),
    (("BAD", (0, 0)), "BAD"),
    (("BAD", (0, 1)), "BAD"),
    (("BAD", (1, 0)), "BAD"),
    (("BAD", (1, 1)), "BAD"),
)


def _pin() -> FiniteMonitor:
    return FiniteMonitor(
        name="pin",
        states=("NOT_AUTHENTICATED", "AUTHENTICATED", "BAD"),
        initial_state="NOT_AUTHENTICATED",
        observations=(("pin_ok", Var("pin_ok")), ("withdraw", Var("withdraw"))),
        transitions=_PIN,
        bad_states=frozenset({"BAD"}),
        plant_variables=("pin_ok", "withdraw"),
    )


def test_withdrawal_is_bad_unless_a_pin_happened_on_an_earlier_step() -> None:
    monitor = _pin()

    assert monitor.initial_state == "NOT_AUTHENTICATED"
    assert step(monitor, "NOT_AUTHENTICATED", (0, 1)) == "BAD"
    assert step(monitor, "NOT_AUTHENTICATED", (1, 1)) == "BAD"
    assert step(monitor, "NOT_AUTHENTICATED", (1, 0)) == "AUTHENTICATED"
    assert step(monitor, "AUTHENTICATED", (0, 1)) == "AUTHENTICATED"
    assert step(monitor, "NOT_AUTHENTICATED", (0, 0)) == "NOT_AUTHENTICATED"
    assert step(monitor, "AUTHENTICATED", (0, 0)) == "AUTHENTICATED"
    assert step(monitor, "AUTHENTICATED", (1, 0)) == "AUTHENTICATED"
    for bits in ((0, 0), (0, 1), (1, 0), (1, 1)):
        assert step(monitor, "BAD", bits) == "BAD"
