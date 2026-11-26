"""Explicit breadth-first safety check over guarded-command models."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import product

from bdd_smc.expressions import evaluate
from bdd_smc.model import Model


@dataclass(frozen=True)
class Verdict:
    reachable: frozenset[tuple[int, ...]]
    result: str


def check(model: Model) -> Verdict:
    initials = _states_where(model, model.initial)
    visited: set[tuple[int, ...]] = set(initials)
    queue: deque[tuple[int, ...]] = deque(initials)
    while queue:
        state = queue.popleft()
        for nxt in model.successors(state):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    unsafe = any(_holds(model, model.bad, state) for state in visited)
    return Verdict(reachable=frozenset(visited), result="FAIL" if unsafe else "PASS")


def _states_where(model: Model, predicate) -> tuple[tuple[int, ...], ...]:
    width = len(model.variables)
    found: list[tuple[int, ...]] = []
    for bits in product((0, 1), repeat=width):
        if _holds(model, predicate, bits):
            found.append(bits)
    return tuple(found)


def _holds(model: Model, predicate, state: tuple[int, ...]) -> bool:
    environment = dict(zip(model.variables, state, strict=True))
    return bool(evaluate(predicate, environment))
