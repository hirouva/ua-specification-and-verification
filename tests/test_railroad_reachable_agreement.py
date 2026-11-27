"""Explicit and symbolic reachable sets for the two railroad models.

The explicit set is the closure of the initial states under ``Model.successors``.
The symbolic set is the concrete current-state assignments of the reachable
BDD returned by ``symbolic.check``.
"""

from __future__ import annotations

from collections import deque
from itertools import product

from bdd_smc.expressions import evaluate
from bdd_smc.fixtures import NAMED_MODELS
from bdd_smc.model import Model
from bdd_smc.symbolic import check as symbolic_check


def _explicit_reachable(model: Model) -> frozenset[tuple[int, ...]]:
    width = len(model.variables)
    initials = [
        bits
        for bits in product((0, 1), repeat=width)
        if evaluate(model.initial, dict(zip(model.variables, bits, strict=True)))
    ]
    seen = set(initials)
    queue: deque[tuple[int, ...]] = deque(initials)
    while queue:
        state = queue.popleft()
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return frozenset(seen)


def _symbolic_reachable(model: Model) -> frozenset[tuple[int, ...]]:
    result = symbolic_check(model)
    manager = result.reachable.manager
    found: set[tuple[int, ...]] = set()
    for bits in product((0, 1), repeat=len(model.variables)):
        point = result.reachable
        for name, bit in zip(model.variables, bits, strict=True):
            variable = manager.var(name)
            point = point & (variable if bit else ~variable)
        if point.satisfiable():
            found.add(bits)
    assert result.reachable_state_count == len(found)
    return frozenset(found)


def test_railroad_explicit_and_symbolic_reachable_sets_agree() -> None:
    for name in ("railroad-textbook", "railroad-corrected"):
        model = NAMED_MODELS[name]()
        assert _explicit_reachable(model) == _symbolic_reachable(model)
