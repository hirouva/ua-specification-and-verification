"""Compare the explicit and symbolic checkers on one model."""

from __future__ import annotations

from dataclasses import dataclass

from bdd_smc.explicit import Verdict, check as explicit_check
from bdd_smc.model import Model
from bdd_smc.symbolic import SymbolicResult, check as symbolic_check


class CrossCheckError(Exception):
    """The explicit and symbolic checkers disagree."""


@dataclass(frozen=True)
class CrossCheckResult:
    symbolic: SymbolicResult
    report: str
    reachable_states: frozenset[tuple[int, ...]] | None = None


def cross_check(model: Model, *, state_limit: int = 4096) -> CrossCheckResult:
    """Run both checkers and compare them when the explicit search finishes."""
    explicit = explicit_check(model, state_limit=state_limit)
    symbolic = symbolic_check(model)
    return compare(model, explicit, symbolic, state_limit=state_limit)


def compare(
    model: Model,
    explicit: Verdict,
    symbolic: SymbolicResult,
    *,
    state_limit: int,
) -> CrossCheckResult:
    if explicit.result == "SKIPPED_LIMIT":
        return CrossCheckResult(
            symbolic=symbolic,
            report="Cross-check: SKIPPED (explicit state limit exceeded)",
        )
    if explicit.result != symbolic.result:
        raise CrossCheckError(
            f"verdict mismatch: explicit {explicit.result}, symbolic {symbolic.result}"
        )
    if symbolic.reachable_state_count > state_limit:
        raise CrossCheckError(
            "reachable-state set mismatch: symbolic state count exceeds the explicit state limit"
        )
    symbolic_states = _current_states(model, symbolic)
    if symbolic_states != explicit.reachable:
        raise CrossCheckError("reachable-state set mismatch")
    return CrossCheckResult(
        symbolic=symbolic,
        report="Engines agree: YES",
        reachable_states=symbolic_states,
    )


def _current_states(model: Model, symbolic: SymbolicResult) -> frozenset[tuple[int, ...]]:
    """Enumerate current-state assignments of a reachable BDD.

    Called only after the explicit search has finished and the current-state
    count is within that search's state limit.
    """
    reachable = symbolic.reachable
    if not reachable.satisfiable():
        return frozenset()
    manager = reachable.manager
    levels = tuple(manager.name_to_var(name) for name in model.variables)
    remaining = reachable
    found: set[tuple[int, ...]] = set()
    while remaining.satisfiable():
        cube = remaining.pick_cube()
        if cube is None:
            break
        partials: list[tuple[int, ...]] = [()]
        point = manager.true()
        for name, level in zip(model.variables, levels, strict=True):
            bit = cube[level]
            if bit is None:
                partials = [state + (0,) for state in partials] + [
                    state + (1,) for state in partials
                ]
                continue
            value = 1 if bit else 0
            partials = [state + (value,) for state in partials]
            variable = manager.var(name)
            point = point & (variable if bit else ~variable)
        found.update(partials)
        remaining = remaining & ~point
    return frozenset(found)
