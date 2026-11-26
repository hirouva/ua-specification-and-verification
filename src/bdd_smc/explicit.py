"""Explicit breadth-first safety check over guarded-command models."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from itertools import product

from bdd_smc.expressions import evaluate
from bdd_smc.model import Model


@dataclass(frozen=True)
class Verdict:
    reachable: frozenset[tuple[int, ...]]
    result: str
    runtime_seconds: float
    reason: str = ""


def check(model: Model, *, state_limit: int = 4096) -> Verdict:
    """Breadth-first safety check.

    ``state_limit`` is the maximum number of reachable states this search may
    materialize. The default is 4096 and each call may choose its own limit.
    A finished reachable set whose size equals the limit is an ordinary
    ``PASS`` or ``FAIL``. ``SKIPPED_LIMIT`` means the search could not be
    completed, including when the initial states alone exceed the limit.

    ``runtime_seconds`` is the elapsed time of this call, measured with
    ``time.perf_counter``. It covers BFS only: initial-state enumeration and
    the search. It does not include BDD compilation. The symbolic checker's
    clock covers compilation plus the fixed point, so the two times are not
    the same measurement.

    Initial states are found by evaluating the initial predicate on assignments
    of the model's variables. That enumeration may examine all ``2^n``
    assignments. ``state_limit`` only caps how many states are retained; it
    does not replace the assignment scan.
    """
    started = time.perf_counter()

    def finish(
        reachable: frozenset[tuple[int, ...]], result: str, *, reason: str = ""
    ) -> Verdict:
        return Verdict(
            reachable=reachable,
            result=result,
            runtime_seconds=time.perf_counter() - started,
            reason=reason,
        )

    initials, initials_exceed = _states_where(model, model.initial, limit=state_limit)
    if initials_exceed:
        return finish(
            frozenset(initials),
            "SKIPPED_LIMIT",
            reason="initial states exceed the explicit state limit",
        )
    visited: set[tuple[int, ...]] = set(initials)
    queue: deque[tuple[int, ...]] = deque(initials)
    while queue:
        state = queue.popleft()
        for nxt in model.successors(state):
            if nxt not in visited:
                if len(visited) == state_limit:
                    return finish(
                        frozenset(visited),
                        "SKIPPED_LIMIT",
                        reason="explicit search reached the state limit before it finished",
                    )
                visited.add(nxt)
                queue.append(nxt)
    unsafe = any(_holds(model, model.bad, state) for state in visited)
    return finish(frozenset(visited), "FAIL" if unsafe else "PASS")


def _states_where(
    model: Model, predicate, *, limit: int
) -> tuple[tuple[tuple[int, ...], ...], bool]:
    width = len(model.variables)
    found: list[tuple[int, ...]] = []
    for bits in product((0, 1), repeat=width):
        if not _holds(model, predicate, bits):
            continue
        if len(found) == limit:
            return tuple(found), True
        found.append(bits)
    return tuple(found), False


def _holds(model: Model, predicate, state: tuple[int, ...]) -> bool:
    environment = dict(zip(model.variables, state, strict=True))
    return bool(evaluate(predicate, environment))
