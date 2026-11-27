"""Compile a guarded-command model to an OxiDD transition relation.

Current and next variables are declared interleaved. The image algorithm
uses the stored variable numbers, not names parsed out of the next-state
variables.
"""

from __future__ import annotations

import time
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


@dataclass(frozen=True)
class SymbolicResult:
    """Safety verdict from the symbolic least fixed point.

    ``compile_seconds`` is the time to build the transition BDD and the
    compiled initial and bad conditions. ``fixed_point_seconds`` is the
    iteration through the verdict. ``runtime_seconds`` is a separate
    ``time.perf_counter`` interval from the start of compilation through the
    verdict, not the sum of those two fields.

    The explicit checker's ``runtime_seconds`` covers BFS only. These clocks
    have different boundaries and are not the same measurement.
    """

    model_name: str
    result: str
    iterations: int
    compile_seconds: float
    fixed_point_seconds: float
    runtime_seconds: float
    reachable_bdd_node_count: int
    reachable_state_count: int
    backend: str
    reachable: oxidd.bdd.BDDFunction
    transition_bdd_node_count: int


def check(model: Model) -> SymbolicResult:
    """Decide ``G NOT Bad`` from the least fixed point of the symbolic image.

    The reachable set stays a BDD. The loop starts at the compiled initial
    condition, unions one image per step, and stops when the Boolean functions
    are equal in this manager. ``iterations`` counts growth steps only.
    """
    started = time.perf_counter()
    compile_started = time.perf_counter()
    compiled = compile_model(model)
    compile_seconds = time.perf_counter() - compile_started

    fixed_started = time.perf_counter()
    reachable = compiled.initial
    iterations = 0
    while True:
        updated = reachable | symbolic_post(compiled, reachable)
        if updated == reachable:
            break
        reachable = updated
        iterations += 1
    result = "FAIL" if (reachable & compiled.bad).satisfiable() else "PASS"
    fixed_point_seconds = time.perf_counter() - fixed_started
    runtime_seconds = time.perf_counter() - started
    width = len(model.variables)
    # sat_count's domain is every declared variable. Next-state variables are
    # unconstrained in the reachable set, so divide them out.
    assignments = reachable.sat_count(2 * width)
    reachable_state_count = assignments // (1 << width)
    return SymbolicResult(
        model_name=model.name,
        result=result,
        iterations=iterations,
        compile_seconds=compile_seconds,
        fixed_point_seconds=fixed_point_seconds,
        runtime_seconds=runtime_seconds,
        reachable_bdd_node_count=reachable.node_count(),
        transition_bdd_node_count=compiled.transition.node_count(),
        reachable_state_count=reachable_state_count,
        backend="symbolic",
        reachable=reachable,
    )


def shortest_counterexample(model: Model) -> tuple[tuple[int, ...], ...] | None:
    """One shortest concrete trace into ``Bad``, or no trace.

    Forward layers are the same cumulative image as ``check``. The walk back
    takes one symbolic predecessor in the previous layer at a time.
    """
    compiled = compile_model(model)
    layer = compiled.initial
    layers = [layer]
    while True:
        if (layer & compiled.bad).satisfiable():
            break
        updated = layer | symbolic_post(compiled, layer)
        if updated == layer:
            return None
        layer = updated
        layers.append(layer)

    state = _pick_current_state(compiled, layers[-1] & compiled.bad)
    trace = [state]
    for previous in reversed(layers[:-1]):
        predecessors = _symbolic_pre(compiled, state) & previous
        state = _pick_current_state(compiled, predecessors)
        trace.append(state)
    trace.reverse()
    return tuple(trace)


def _symbolic_pre(
    compiled: CompiledModel, state: tuple[int, ...]
) -> oxidd.bdd.BDDFunction:
    """Current states that step to this concrete state in one transition."""
    target = compiled.manager.true()
    for variable, bit in zip(compiled.nxt, state, strict=True):
        target = target & (variable if bit else ~variable)
    joint = compiled.transition & target
    next_cube = compiled.manager.true()
    for variable in compiled.nxt:
        next_cube = next_cube & variable
    return joint.exists(next_cube)


def _pick_current_state(
    compiled: CompiledModel, states: oxidd.bdd.BDDFunction
) -> tuple[int, ...]:
    cube = states.pick_cube()
    if cube is None:
        raise RuntimeError("expected a satisfying assignment")
    bits: list[int] = []
    for level in compiled.current_numbers:
        bit = cube[level]
        if bit is None:
            # One satisfying assignment for a don't-care variable, not a missing value.
            bits.append(0)
        else:
            bits.append(1 if bit else 0)
    return tuple(bits)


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
