"""Compile a plant and a finite monitor into one guarded-command model.

Monitor states and observation patterns are enumerated. The plant state
space is not. Every right-hand side is evaluated in the old state.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from itertools import product
from types import MappingProxyType

from bdd_smc.expressions import And, Const, Expr, Not, Or, Var, variable_names
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.monitor import FiniteMonitor, MonitorError


def _bit_count(state_count: int) -> int:
    if state_count <= 1:
        return 1
    return (state_count - 1).bit_length()


def _encode(index: int, width: int) -> tuple[int, ...]:
    return tuple((index >> bit) & 1 for bit in range(width))


def _conjunction(parts: list[Expr]) -> Expr:
    if not parts:
        return Const(True)
    acc = parts[0]
    for part in parts[1:]:
        acc = And(acc, part)
    return acc


def _disjunction(parts: list[Expr]) -> Expr:
    if not parts:
        return Const(False)
    acc = parts[0]
    for part in parts[1:]:
        acc = Or(acc, part)
    return acc


def _substitute(expr: Expr, replacement: Mapping[str, Expr]) -> Expr:
    if isinstance(expr, Const):
        return expr
    if isinstance(expr, Var):
        return replacement.get(expr.name, expr)
    if isinstance(expr, Not):
        return Not(_substitute(expr.expr, replacement))
    if isinstance(expr, And):
        return And(
            _substitute(expr.lhs, replacement),
            _substitute(expr.rhs, replacement),
        )
    if isinstance(expr, Or):
        return Or(
            _substitute(expr.lhs, replacement),
            _substitute(expr.rhs, replacement),
        )
    return type(expr)(
        _substitute(expr.lhs, replacement),
        _substitute(expr.rhs, replacement),
    )


def _bits_equal(names: tuple[str, ...], code: tuple[int, ...]) -> Expr:
    parts: list[Expr] = []
    for name, bit in zip(names, code, strict=True):
        parts.append(Var(name) if bit else Not(Var(name)))
    return _conjunction(parts)


def _observation_match(
    monitor: FiniteMonitor,
    vector: tuple[int, ...],
    replacement: Mapping[str, Expr],
) -> Expr:
    parts: list[Expr] = []
    for (_, expr), bit in zip(monitor.observations, vector, strict=True):
        observed = _substitute(expr, replacement)
        parts.append(observed if bit else Not(observed))
    return _conjunction(parts)


def _target_replacement(plant: Model, updates: Mapping[str, Expr]) -> dict[str, Expr]:
    return {
        name: updates[name] if name in updates else Var(name) for name in plant.variables
    }


@dataclass(frozen=True)
class ProductResult:
    model: Model
    plant_variables: tuple[str, ...]
    monitor_variables: tuple[str, ...]
    monitor_state_codes: Mapping[str, tuple[int, ...]]


def build_monitored_product(plant: Model, monitor: FiniteMonitor) -> ProductResult:
    width = _bit_count(len(monitor.states))
    monitor_variables = tuple(f"{monitor.name}_b{index}" for index in range(width))
    plant_names = set(plant.variables)
    for name in monitor_variables:
        if name in plant_names:
            raise MonitorError(f"monitor variable collides with a plant variable: {name}")
    for _, expr in monitor.observations:
        unknown = variable_names(expr) - plant_names
        if unknown:
            raise MonitorError(f"undeclared plant variable: {sorted(unknown)[0]}")

    codes = {
        state: _encode(index, width) for index, state in enumerate(monitor.states)
    }
    vectors = tuple(product((0, 1), repeat=len(monitor.observations)))
    identity = _target_replacement(plant, {})

    initial_cases = [
        And(
            _observation_match(monitor, vector, identity),
            _bits_equal(
                monitor_variables,
                codes[monitor.transitions[(monitor.initial_state, vector)]],
            ),
        )
        for vector in vectors
    ]
    bad_cases = [
        _bits_equal(monitor_variables, codes[state])
        for state in monitor.states
        if state in monitor.bad_states
    ]
    if plant.commands:
        enabled = plant.commands[0].guard
        for command in plant.commands[1:]:
            enabled = Or(enabled, command.guard)
        stutter_guard: Expr = Not(enabled)
    else:
        stutter_guard = Const(True)

    commands: list[GuardedCommand] = []
    sources: list[tuple[str, Expr, dict[str, Expr]]] = [
        (command.name, command.guard, dict(command.updates)) for command in plant.commands
    ]
    sources.append(("stutter", stutter_guard, {}))
    for source_name, guard, updates in sources:
        replacement = _target_replacement(plant, updates)
        for state_index, state in enumerate(monitor.states):
            for vector in vectors:
                nxt = monitor.transitions[(state, vector)]
                code = codes[nxt]
                vector_text = "".join(str(bit) for bit in vector) or "e"
                commands.append(
                    GuardedCommand(
                        name=f"{source_name}__q{state_index}__{vector_text}",
                        guard=And(
                            And(guard, _bits_equal(monitor_variables, codes[state])),
                            _observation_match(monitor, vector, replacement),
                        ),
                        updates={
                            **updates,
                            **{
                                name: Const(bool(bit))
                                for name, bit in zip(monitor_variables, code, strict=True)
                            },
                        },
                    )
                )

    model = Model(
        name=f"{plant.name}+{monitor.name}",
        variables=plant.variables + monitor_variables,
        initial=And(plant.initial, _disjunction(initial_cases)),
        bad=Or(plant.bad, _disjunction(bad_cases)),
        commands=tuple(commands),
    )
    return ProductResult(
        model=model,
        plant_variables=plant.variables,
        monitor_variables=monitor_variables,
        monitor_state_codes=MappingProxyType(codes),
    )
