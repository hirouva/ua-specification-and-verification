"""Traffic plants and the red-preceded-by-yellow monitor.

These are the section 4 examples. Named CLI models stay elsewhere.
"""

from __future__ import annotations

from bdd_smc.expressions import And, Const, Expr, Not, Or, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.monitor import FiniteMonitor

_VARIABLES = ("red", "yellow", "green")

# (red, yellow). Red is tested before yellow, including at the first observation.
_TRANSITIONS = (
    (("NO_PREVIOUS_YELLOW", (0, 0)), "NO_PREVIOUS_YELLOW"),
    (("NO_PREVIOUS_YELLOW", (0, 1)), "PREVIOUS_YELLOW"),
    (("NO_PREVIOUS_YELLOW", (1, 0)), "BAD"),
    (("NO_PREVIOUS_YELLOW", (1, 1)), "BAD"),
    (("PREVIOUS_YELLOW", (0, 0)), "NO_PREVIOUS_YELLOW"),
    (("PREVIOUS_YELLOW", (0, 1)), "PREVIOUS_YELLOW"),
    (("PREVIOUS_YELLOW", (1, 0)), "NO_PREVIOUS_YELLOW"),
    (("PREVIOUS_YELLOW", (1, 1)), "PREVIOUS_YELLOW"),
    (("BAD", (0, 0)), "BAD"),
    (("BAD", (0, 1)), "BAD"),
    (("BAD", (1, 0)), "BAD"),
    (("BAD", (1, 1)), "BAD"),
)


def red_preceded_by_yellow() -> FiniteMonitor:
    return FiniteMonitor(
        name="traffic",
        states=("NO_PREVIOUS_YELLOW", "PREVIOUS_YELLOW", "BAD"),
        initial_state="NO_PREVIOUS_YELLOW",
        observations=(("red", Var("red")), ("yellow", Var("yellow"))),
        transitions=_TRANSITIONS,
        bad_states=frozenset({"BAD"}),
        plant_variables=_VARIABLES,
    )


def _lit(name: str, on: bool) -> Expr:
    variable = Var(name)
    return variable if on else Not(variable)


def _phase(red: bool, yellow: bool, green: bool) -> Expr:
    return And(And(_lit("red", red), _lit("yellow", yellow)), _lit("green", green))


def _set_lamps(red: bool, yellow: bool, green: bool) -> dict[str, Expr]:
    return {
        "red": Const(red),
        "yellow": Const(yellow),
        "green": Const(green),
    }


def _exactly_one_bad() -> Expr:
    red, yellow, green = Var("red"), Var("yellow"), Var("green")
    at_least_one = Or(Or(red, yellow), green)
    at_most_one = And(
        And(Not(And(red, yellow)), Not(And(red, green))),
        Not(And(yellow, green)),
    )
    return Not(And(at_least_one, at_most_one))


def _cycle() -> tuple[GuardedCommand, ...]:
    return (
        GuardedCommand(
            name="green_to_yellow",
            guard=_phase(False, False, True),
            updates=_set_lamps(False, True, False),
        ),
        GuardedCommand(
            name="yellow_to_red",
            guard=_phase(False, True, False),
            updates=_set_lamps(True, False, False),
        ),
        GuardedCommand(
            name="red_to_green",
            guard=_phase(True, False, False),
            updates=_set_lamps(False, False, True),
        ),
    )


def traffic_history_unsafe() -> Model:
    shortcut = GuardedCommand(
        name="green_to_red",
        guard=_phase(False, False, True),
        updates=_set_lamps(True, False, False),
    )
    return Model(
        name="traffic-history-unsafe",
        variables=_VARIABLES,
        initial=_phase(False, False, True),
        bad=_exactly_one_bad(),
        commands=_cycle() + (shortcut,),
    )


def traffic_history_initial_red() -> Model:
    return Model(
        name="traffic-history-initial-red",
        variables=_VARIABLES,
        initial=_phase(True, False, False),
        bad=_exactly_one_bad(),
        commands=_cycle(),
    )


def traffic_history_empty_initial() -> Model:
    return Model(
        name="traffic-history-empty-initial",
        variables=_VARIABLES,
        initial=Const(False),
        bad=_exactly_one_bad(),
        commands=_cycle(),
    )


def traffic_history_safe() -> Model:
    return Model(
        name="traffic-history-safe",
        variables=_VARIABLES,
        initial=_phase(False, False, True),
        bad=_exactly_one_bad(),
        commands=_cycle(),
    )
