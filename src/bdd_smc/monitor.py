"""Validated finite deterministic monitors."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product
from types import MappingProxyType

from bdd_smc.expressions import Expr, variable_names


class MonitorError(ValueError):
    """The finite monitor definition is malformed."""


def monitor_bit_count(state_count: int) -> int:
    if state_count <= 1:
        return 1
    return (state_count - 1).bit_length()


def _bit_vectors(width: int) -> tuple[tuple[int, ...], ...]:
    if width == 0:
        return ((),)
    return tuple(product((0, 1), repeat=width))


def _transition_pairs(
    transitions: Mapping[tuple[str, tuple[int, ...]], str]
    | Iterable[tuple[tuple[str, tuple[int, ...]], str]],
) -> Iterable[tuple[tuple[str, tuple[int, ...]], str]]:
    if isinstance(transitions, Mapping):
        return transitions.items()
    return transitions


def _validate(
    name: str,
    states: tuple[str, ...],
    initial_state: str,
    observations: tuple[tuple[str, Expr], ...],
    transitions: Mapping[tuple[str, tuple[int, ...]], str]
    | Iterable[tuple[tuple[str, tuple[int, ...]], str]],
    bad_states: frozenset[str],
    plant_variables: tuple[str, ...],
) -> Mapping[tuple[str, tuple[int, ...]], str]:
    if len(states) == 0:
        raise MonitorError("a monitor needs at least one state")
    seen_states: set[str] = set()
    for state in states:
        if not isinstance(state, str) or state == "":
            raise MonitorError("a state name must be a non-empty string")
        if state in seen_states:
            raise MonitorError(f"duplicate state name: {state}")
        seen_states.add(state)

    seen_observations: set[str] = set()
    for observation in observations:
        if not isinstance(observation, tuple) or len(observation) != 2:
            raise MonitorError("an observation must be a name and a predicate")
        obs_name, expr = observation
        if not isinstance(obs_name, str) or obs_name == "":
            raise MonitorError("an observation name must be a non-empty string")
        if obs_name in seen_observations:
            raise MonitorError(f"duplicate observation name: {obs_name}")
        seen_observations.add(obs_name)
        if not isinstance(expr, Expr):
            raise MonitorError("an observation predicate must be a Boolean expression")
        unknown = variable_names(expr) - set(plant_variables)
        if unknown:
            undeclared = sorted(unknown)[0]
            raise MonitorError(f"undeclared plant variable: {undeclared}")

    plant = set(plant_variables)
    for index in range(monitor_bit_count(len(states))):
        bit_name = f"{name}_b{index}"
        if bit_name in plant:
            raise MonitorError(f"monitor variable collides with a plant variable: {bit_name}")

    if initial_state not in seen_states:
        raise MonitorError(f"unknown initial state: {initial_state}")
    for bad in bad_states:
        if bad not in seen_states:
            raise MonitorError(f"unknown bad state: {bad}")

    width = len(observations)
    table: dict[tuple[str, tuple[int, ...]], str] = {}
    for item in _transition_pairs(transitions):
        if not isinstance(item, tuple) or len(item) != 2:
            raise MonitorError("a transition must map one observation key to one next state")
        key, destination = item
        if not isinstance(key, tuple) or len(key) != 2:
            raise MonitorError("a transition key must be a state and an observation vector")
        source, bits = key
        if not isinstance(bits, tuple) or len(bits) != width:
            raise MonitorError("an observation key has the wrong length")
        if any(type(bit) is not int or bit not in (0, 1) for bit in bits):
            raise MonitorError("an observation key must be Boolean bits")
        if source not in seen_states:
            raise MonitorError(f"extra transition: {source}")
        if key in table:
            raise MonitorError("two next states for one key")
        if destination not in seen_states:
            raise MonitorError(f"unknown destination: {destination}")
        table[key] = destination

    expected = {(state, bits) for state in states for bits in _bit_vectors(width)}
    if set(table) != expected:
        missing = expected - set(table)
        if missing:
            raise MonitorError("missing transition")
        raise MonitorError("extra transition")

    for source, bits in expected:
        if source in bad_states and table[(source, bits)] not in bad_states:
            raise MonitorError("a bad state must move only to a bad state")
    return table


@dataclass(frozen=True)
class FiniteMonitor:
    name: str
    states: tuple[str, ...]
    initial_state: str
    observations: tuple[tuple[str, Expr], ...]
    transitions: Mapping[tuple[str, tuple[int, ...]], str]
    bad_states: frozenset[str]

    def __init__(
        self,
        name: str,
        states: tuple[str, ...],
        initial_state: str,
        observations: tuple[tuple[str, Expr], ...],
        transitions: Mapping[tuple[str, tuple[int, ...]], str]
        | Iterable[tuple[tuple[str, tuple[int, ...]], str]],
        bad_states: frozenset[str],
        plant_variables: tuple[str, ...],
    ) -> None:
        table = _validate(
            name,
            states,
            initial_state,
            observations,
            transitions,
            frozenset(bad_states),
            plant_variables,
        )
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "states", tuple(states))
        object.__setattr__(self, "initial_state", initial_state)
        object.__setattr__(self, "observations", tuple(observations))
        object.__setattr__(self, "transitions", MappingProxyType(table))
        object.__setattr__(self, "bad_states", frozenset(bad_states))


def step(monitor: FiniteMonitor, state: str, observation: tuple[int, ...]) -> str:
    """Return the next monitor state. The monitor does not record the trace."""
    return monitor.transitions[(state, observation)]
