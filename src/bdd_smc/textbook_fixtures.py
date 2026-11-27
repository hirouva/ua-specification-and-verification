"""Guarded-command encodings of textbook case studies.

These commands are a project encoding of the traffic-signal propositions in
Baier and Katoen, Example 3.23. The textbook does not draw these commands.
"""

from __future__ import annotations

from bdd_smc.expressions import And, Const, Expr, Not, Or, Var
from bdd_smc.model import GuardedCommand, Model

_VARIABLES = ("red", "yellow", "green")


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


def traffic_bad() -> Expr:
    """At least one lamp and at most one lamp, negated."""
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


def traffic_safe() -> Model:
    return _traffic("traffic-safe", _cycle())


def traffic_dark() -> Model:
    """Safe cycle plus one command from green that turns every lamp off."""
    fault = GuardedCommand(
        name="green_to_dark",
        guard=_phase(False, False, True),
        updates=_set_lamps(False, False, False),
    )
    return _traffic("traffic-dark", _cycle() + (fault,))


def traffic_overlap() -> Model:
    """Safe cycle plus one command from green that lights red and yellow."""
    fault = GuardedCommand(
        name="green_to_red_yellow",
        guard=_phase(False, False, True),
        updates=_set_lamps(True, True, False),
    )
    return _traffic("traffic-overlap", _cycle() + (fault,))


def _traffic(name: str, commands: tuple[GuardedCommand, ...]) -> Model:
    return Model(
        name=name,
        variables=_VARIABLES,
        initial=_phase(False, False, True),
        bad=traffic_bad(),
        commands=commands,
    )
