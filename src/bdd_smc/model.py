"""Guarded-command models and explicit successors."""

from __future__ import annotations

from dataclasses import dataclass

from bdd_smc.expressions import Expr, evaluate, variable_names


class ModelError(ValueError):
    """The guarded-command model is not a valid transition system."""


@dataclass(frozen=True)
class GuardedCommand:
    name: str
    guard: Expr
    updates: dict[str, Expr]


@dataclass(frozen=True)
class Model:
    name: str
    variables: tuple[str, ...]
    initial: Expr
    bad: Expr
    commands: tuple[GuardedCommand, ...]

    def __post_init__(self) -> None:
        seen: set[str] = set()
        for name in self.variables:
            if name in seen:
                raise ModelError(f"duplicate variable name: {name}")
            seen.add(name)
        seen_commands: set[str] = set()
        declared = set(self.variables)
        for command in self.commands:
            if command.name in seen_commands:
                raise ModelError(f"duplicate command name: {command.name}")
            seen_commands.add(command.name)
            for target in command.updates:
                if target not in declared:
                    raise ModelError(f"unknown update target: {target}")
        expressions = [self.initial, self.bad]
        for command in self.commands:
            expressions.append(command.guard)
            expressions.extend(command.updates.values())
        for expr in expressions:
            unknown = variable_names(expr) - declared
            if unknown:
                name = sorted(unknown)[0]
                raise ModelError(f"unknown variable: {name}")

    def successors(self, state: tuple[int, ...]) -> tuple[tuple[int, ...], ...]:
        environment = dict(zip(self.variables, state, strict=True))
        found: list[tuple[int, ...]] = []
        for command in self.commands:
            if not evaluate(command.guard, environment):
                continue
            nxt = dict(environment)
            for name, expr in command.updates.items():
                nxt[name] = evaluate(expr, environment)
            found.append(tuple(nxt[name] for name in self.variables))
        # No enabled command: stutter so the relation stays total. Reachability
        # is unchanged because the self-loop adds no new state.
        if not found:
            return (tuple(state),)
        return tuple(found)
