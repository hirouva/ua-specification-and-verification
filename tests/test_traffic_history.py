"""History safety of the traffic cycle, checked on the compiled product.

Expected colors and verdicts are the M8 section 4 literals. Reachable-set
agreement comes from the existing cross-check. The trace comes from
``shortest_counterexample``.
"""

from collections import deque
from itertools import product

from bdd_smc.cross_check import cross_check
from bdd_smc.expressions import evaluate
from bdd_smc.model import Model
from bdd_smc.monitor import step
from bdd_smc.monitor_fixtures import (
    red_preceded_by_yellow,
    traffic_history_empty_initial,
    traffic_history_initial_red,
    traffic_history_safe,
    traffic_history_unsafe,
)
from bdd_smc.monitor_product import ProductResult, build_monitored_product
from bdd_smc.symbolic import check, shortest_counterexample

GREEN = (0, 0, 1)
YELLOW = (0, 1, 0)
RED = (1, 0, 0)


def test_safe_cycle_passes_and_has_no_counterexample() -> None:
    plant = traffic_history_safe()
    assert plant.successors(GREEN) == (YELLOW,)
    assert plant.successors(YELLOW) == (RED,)
    assert plant.successors(RED) == (GREEN,)

    product = build_monitored_product(plant, red_preceded_by_yellow())
    assert check(product.model).result == "PASS"
    assert shortest_counterexample(product.model) is None


def _holds(model: Model, predicate, state: tuple[int, ...]) -> bool:
    environment = dict(zip(model.variables, state, strict=True))
    return bool(evaluate(predicate, environment))


def _shortest_bad_length(model: Model) -> int:
    """Breadth-first distance in states, independent of the symbolic walk."""
    initials = [
        state
        for state in product((0, 1), repeat=len(model.variables))
        if _holds(model, model.initial, state)
    ]
    queue: deque[tuple[tuple[int, ...], int]] = deque((state, 1) for state in initials)
    seen = set(initials)
    while queue:
        state, length = queue.popleft()
        if _holds(model, model.bad, state):
            return length
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, length + 1))
    raise AssertionError("no bad state is reachable")


def _assert_symbolic_trace(plant: Model, compiled: ProductResult, trace) -> None:
    model = compiled.model
    monitor = red_preceded_by_yellow()
    assert trace is not None
    assert len(trace) == _shortest_bad_length(model)
    assert _holds(model, model.initial, trace[0])
    assert _holds(model, model.bad, trace[-1])
    for source, target in zip(trace, trace[1:]):
        assert target in model.successors(source)

    width = len(compiled.plant_variables)
    plant_trace = tuple(state[:width] for state in trace)
    for source, target in zip(plant_trace, plant_trace[1:]):
        assert target in plant.successors(source)

    by_code = {code: name for name, code in compiled.monitor_state_codes.items()}
    location = monitor.initial_state
    for state in trace:
        observation = state[: len(monitor.observations)]
        location = step(monitor, location, observation)
        assert by_code[state[width:]] == location


def test_green_to_red_shortcut_fails_with_green_then_red() -> None:
    plant = traffic_history_unsafe()
    compiled = build_monitored_product(plant, red_preceded_by_yellow())
    assert check(compiled.model).result == "FAIL"

    trace = shortest_counterexample(compiled.model)
    _assert_symbolic_trace(plant, compiled, trace)
    width = len(compiled.plant_variables)
    assert tuple(state[:width] for state in trace) == (GREEN, RED)


def test_initially_red_fails_in_one_state() -> None:
    plant = traffic_history_initial_red()
    compiled = build_monitored_product(plant, red_preceded_by_yellow())
    assert check(compiled.model).result == "FAIL"

    trace = shortest_counterexample(compiled.model)
    _assert_symbolic_trace(plant, compiled, trace)
    assert trace is not None
    assert len(trace) == 1
    assert trace[0][: len(compiled.plant_variables)] == RED


def test_unmonitored_shortcut_still_passes_exactly_one_lamp() -> None:
    assert check(traffic_history_unsafe()).result == "PASS"


def test_empty_initial_passes_with_no_trace() -> None:
    compiled = build_monitored_product(
        traffic_history_empty_initial(), red_preceded_by_yellow()
    )
    assert check(compiled.model).result == "PASS"
    assert shortest_counterexample(compiled.model) is None


def test_explicit_and_symbolic_reachable_sets_agree() -> None:
    plants = (
        traffic_history_safe(),
        traffic_history_unsafe(),
        traffic_history_initial_red(),
        traffic_history_empty_initial(),
    )
    for plant in plants:
        compared = cross_check(build_monitored_product(plant, red_preceded_by_yellow()).model)
        assert compared.report == "Engines agree: YES"
        assert compared.reachable_states is not None
