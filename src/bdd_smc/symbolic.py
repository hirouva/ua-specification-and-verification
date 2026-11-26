"""Compile a guarded-command model to an OxiDD transition relation.

Current and next variables are declared interleaved. The image algorithm
uses the stored variable numbers, not names parsed out of the next-state
variables.
"""

from __future__ import annotations

from dataclasses import dataclass

import oxidd.bdd

from bdd_smc.expressions import And, Const, Expr, Not, Or, Var, Xor
from bdd_smc.model import Model

INNER_NODE_CAPACITY = 1_000_000
APPLY_CACHE_CAPACITY = 1_000_000
THREADS = 1


@dataclass(frozen=True)
class CompiledModel:
    manager: oxidd.bdd.BDDManager
    current: tuple[oxidd.bdd.BDDFunction, ...]
    nxt: tuple[oxidd.bdd.BDDFunction, ...]
    current_numbers: tuple[int, ...]
    next_numbers: tuple[int, ...]
    initial: oxidd.bdd.BDDFunction
    bad: oxidd.bdd.BDDFunction
    transition: oxidd.bdd.BDDFunction


def compile_model(model: Model) -> CompiledModel:
    manager = oxidd.bdd.BDDManager(INNER_NODE_CAPACITY, APPLY_CACHE_CAPACITY, THREADS)
    declared: list[str] = []
    for index, name in enumerate(model.variables):
        declared.append(name)
        declared.append(f"\x00next:{index}")
    manager.add_named_vars(declared)

    current = tuple(manager.var(name) for name in model.variables)
    nxt = tuple(manager.var(f"\x00next:{index}") for index in range(len(model.variables)))
    current_numbers = tuple(manager.name_to_var(name) for name in model.variables)
    next_numbers = tuple(
        manager.name_to_var(f"\x00next:{index}") for index in range(len(model.variables))
    )
    by_name = dict(zip(model.variables, current, strict=True))
    return CompiledModel(
        manager=manager,
        current=current,
        nxt=nxt,
        current_numbers=current_numbers,
        next_numbers=next_numbers,
        initial=_compile_expr(model.initial, manager, by_name),
        bad=_compile_expr(model.bad, manager, by_name),
        transition=_transition(model, manager, by_name, current, nxt),
    )


def symbolic_post(
    compiled: CompiledModel, reachable: oxidd.bdd.BDDFunction
) -> oxidd.bdd.BDDFunction:
    """One-step image of ``reachable`` under the compiled transition relation."""
    joint = reachable & compiled.transition
    current_cube = compiled.manager.true()
    for variable in compiled.current:
        current_cube = current_cube & variable
    post_prime = joint.exists(current_cube)
    pairs = zip(compiled.next_numbers, compiled.current, strict=True)
    substitution = post_prime.make_substitution(pairs)
    return post_prime.substitute(substitution)


def _transition(model, manager, by_name, current, nxt):
    true = manager.true()
    false = manager.false()
    commands = false
    guards_false = true
    for command in model.commands:
        guard = _compile_expr(command.guard, manager, by_name)
        guards_false = guards_false & ~guard
        relation = guard
        for variable, now, later in zip(model.variables, current, nxt, strict=True):
            if variable in command.updates:
                updated = _compile_expr(command.updates[variable], manager, by_name)
            else:
                updated = now
            relation = relation & ~(later ^ updated)
        commands = commands | relation
    stutter = guards_false
    for now, later in zip(current, nxt, strict=True):
        stutter = stutter & ~(later ^ now)
    return commands | stutter


def _compile_expr(expr: Expr, manager, by_name: dict[str, oxidd.bdd.BDDFunction]):
    if isinstance(expr, Const):
        return manager.true() if expr.value else manager.false()
    if isinstance(expr, Var):
        return by_name[expr.name]
    if isinstance(expr, Not):
        return ~_compile_expr(expr.expr, manager, by_name)
    if isinstance(expr, And):
        return _compile_expr(expr.lhs, manager, by_name) & _compile_expr(expr.rhs, manager, by_name)
    if isinstance(expr, Or):
        return _compile_expr(expr.lhs, manager, by_name) | _compile_expr(expr.rhs, manager, by_name)
    if isinstance(expr, Xor):
        return _compile_expr(expr.lhs, manager, by_name) ^ _compile_expr(expr.rhs, manager, by_name)
    raise TypeError(f"unknown expression: {type(expr).__name__}")
