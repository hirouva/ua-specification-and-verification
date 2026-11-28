"""PIN-before-withdrawal history, checked on the generic monitored product."""

from collections import deque

from bdd_smc.auth_history import (
    auth_history_long_cycle,
    auth_history_safe,
    auth_history_same_step,
    auth_history_unsafe,
    pin_history_monitor,
)
from bdd_smc.cross_check import cross_check
from bdd_smc.expressions import evaluate
from bdd_smc.model import Model
from bdd_smc.monitor import FiniteMonitor, step
from bdd_smc.monitor_product import ProductResult, build_monitored_product
from bdd_smc.symbolic import check, shortest_counterexample


def _holds(model: Model, predicate, state: tuple[int, ...]) -> bool:
    environment = dict(zip(model.variables, state, strict=True))
    return bool(evaluate(predicate, environment))


def _initials(model: Model) -> list[tuple[int, ...]]:
    found: list[tuple[int, ...]] = []
    width = len(model.variables)
    for index in range(1 << width):
        state = tuple((index >> bit) & 1 for bit in range(width))
        if _holds(model, model.initial, state):
            found.append(state)
    return found


def _shortest_bad_transitions(model: Model) -> int | None:
    """BFS distance on Model.successors. Independent of the symbolic trace."""
    queue: deque[tuple[tuple[int, ...], int]] = deque((state, 0) for state in _initials(model))
    seen = {state for state, _ in queue}
    while queue:
        state, distance = queue.popleft()
        if _holds(model, model.bad, state):
            return distance
        for nxt in model.successors(state):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, distance + 1))
    return None


def _decode(result: ProductResult, state: tuple[int, ...]) -> tuple[tuple[int, ...], str]:
    width = len(result.plant_variables)
    code = state[width:]
    names = {bits: name for name, bits in result.monitor_state_codes.items()}
    return state[:width], names[code]


def _observe(monitor: FiniteMonitor, plant: Model, state: tuple[int, ...]) -> tuple[int, ...]:
    environment = dict(zip(plant.variables, state, strict=True))
    return tuple(int(evaluate(expr, environment)) for _, expr in monitor.observations)


def test_safe_plant_passes_with_no_symbolic_trace() -> None:
    product = build_monitored_product(auth_history_safe(), pin_history_monitor())

    assert check(product.model).result == "PASS"
    assert shortest_counterexample(product.model) is None


def test_withdrawal_without_an_earlier_pin_has_a_shortest_symbolic_trace() -> None:
    plant = auth_history_unsafe()
    monitor = pin_history_monitor()
    product = build_monitored_product(plant, monitor)
    trace = shortest_counterexample(product.model)

    assert check(product.model).result == "FAIL"
    assert trace is not None
    assert _shortest_bad_transitions(product.model) == 1
    assert len(trace) - 1 == 1
    assert _holds(product.model, product.model.initial, trace[0])
    assert _holds(product.model, product.model.bad, trace[-1])
    for source, target in zip(trace, trace[1:]):
        assert target in product.model.successors(source)

    projected = tuple(_decode(product, state)[0] for state in trace)
    for source, target in zip(projected, projected[1:]):
        assert target in plant.successors(source)

    monitor_states = []
    q = monitor.initial_state
    for plant_state in projected:
        q = step(monitor, q, _observe(monitor, plant, plant_state))
        monitor_states.append(q)
    assert tuple(_decode(product, state)[1] for state in trace) == tuple(monitor_states)
    assert monitor_states[0] == "NOT_AUTHENTICATED"
    assert monitor_states[-1] == "BAD"
    assert projected[0] == (0, 0)
    assert projected[-1] == (0, 1)


def test_same_step_pin_and_withdrawal_from_unauthenticated_is_a_violation() -> None:
    plant = auth_history_same_step()
    monitor = pin_history_monitor()
    product = build_monitored_product(plant, monitor)
    trace = shortest_counterexample(product.model)

    assert trace is not None
    assert len(trace) - 1 == _shortest_bad_transitions(product.model) == 1
    projected = tuple(_decode(product, state)[0] for state in trace)
    q = monitor.initial_state
    stepped = []
    for plant_state in projected:
        q = step(monitor, q, _observe(monitor, plant, plant_state))
        stepped.append(q)
    assert tuple(_decode(product, state)[1] for state in trace) == tuple(stepped)
    assert stepped == ["NOT_AUTHENTICATED", "BAD"]
    assert projected == ((0, 0), (1, 1))


def test_a_pin_many_steps_earlier_stays_authenticated_on_a_long_cycle() -> None:
    plant = auth_history_long_cycle()
    monitor = pin_history_monitor()
    assert len(monitor.states) == 3
    product = build_monitored_product(plant, monitor)

    queue: deque[tuple[int, ...]] = deque(_initials(plant))
    parent: dict[tuple[int, ...], tuple[int, ...] | None] = {queue[0]: None}
    goal = None
    while queue:
        state = queue.popleft()
        if state[1] == 1:
            goal = state
            break
        for nxt in plant.successors(state):
            if nxt not in parent:
                parent[nxt] = state
                queue.append(nxt)
    assert goal is not None
    plant_trace: list[tuple[int, ...]] = []
    cursor: tuple[int, ...] | None = goal
    while cursor is not None:
        plant_trace.append(cursor)
        cursor = parent[cursor]
    plant_trace.reverse()
    assert len(plant_trace) - 1 > len(monitor.states)

    q = monitor.initial_state
    stepped = []
    for state in plant_trace:
        q = step(monitor, q, _observe(monitor, plant, state))
        stepped.append(q)
    assert stepped[0] == "NOT_AUTHENTICATED"
    assert stepped[1:] == ["AUTHENTICATED"] * (len(plant_trace) - 1)

    product_state = _initials(product.model)[0]
    assert _decode(product, product_state) == (plant_trace[0], stepped[0])
    for plant_state, monitor_state in zip(plant_trace[1:], stepped[1:]):
        successors = product.model.successors(product_state)
        product_state = next(
            nxt
            for nxt in successors
            if _decode(product, nxt) == (plant_state, monitor_state)
        )
    assert check(product.model).result == "PASS"
    assert shortest_counterexample(product.model) is None


def test_explicit_and_symbolic_reachable_sets_agree() -> None:
    monitor = pin_history_monitor()
    for plant in (
        auth_history_safe(),
        auth_history_unsafe(),
        auth_history_same_step(),
        auth_history_long_cycle(),
    ):
        product = build_monitored_product(plant, monitor)
        compared = cross_check(product.model)
        assert compared.report == "Engines agree: YES"
        assert compared.reachable_states is not None
        assert compared.symbolic.reachable_state_count == len(compared.reachable_states)
