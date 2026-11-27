"""Named models the CLI can list and check.

The false-initial model stays a test helper and is not registered here.
"""

from __future__ import annotations

from bdd_smc.expressions import And, Const, Expr, Not, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.textbook_fixtures import traffic_dark, traffic_overlap, traffic_safe


def mutex_safe() -> Model:
    p = Var("p")
    q = Var("q")
    return Model(
        name="mutex-safe",
        variables=("p", "q"),
        initial=And(Not(p), Not(q)),
        bad=And(p, q),
        commands=(
            GuardedCommand(name="enter_p", guard=And(Not(p), Not(q)), updates={"p": Const(True)}),
            GuardedCommand(name="exit_p", guard=And(p, Not(q)), updates={"p": Const(False)}),
            GuardedCommand(name="enter_q", guard=And(Not(p), Not(q)), updates={"q": Const(True)}),
            GuardedCommand(name="exit_q", guard=And(Not(p), q), updates={"q": Const(False)}),
        ),
    )


def mutex_unsafe() -> Model:
    safe = mutex_safe()
    return Model(
        name="mutex-unsafe",
        variables=safe.variables,
        initial=safe.initial,
        bad=safe.bad,
        commands=safe.commands
        + (
            GuardedCommand(
                name="buggy_enter_q",
                guard=And(Var("p"), Not(Var("q"))),
                updates={"q": Const(True)},
            ),
        ),
    )


def _conjunction(parts: tuple[Expr, ...]) -> Expr:
    combined = parts[0]
    for part in parts[1:]:
        combined = And(combined, part)
    return combined


def toggle_n(n: int) -> Model:
    """n bits, all false at the start, one unconditional toggle per bit.

    Bad is the single state in which every bit is true.
    """
    if n < 1:
        raise ValueError(f"toggle size must be at least 1, got {n}")
    names = tuple(f"b_{index}" for index in range(n))
    variables = tuple(Var(name) for name in names)
    return Model(
        name=f"toggle-{n}",
        variables=names,
        initial=_conjunction(tuple(Not(variable) for variable in variables)),
        bad=_conjunction(variables),
        commands=tuple(
            GuardedCommand(
                name=f"toggle_{name}",
                guard=Const(True),
                updates={name: Not(Var(name))},
            )
            for name in names
        ),
    )


NAMED_MODELS = {
    "mutex-safe": mutex_safe,
    "mutex-unsafe": mutex_unsafe,
    "traffic-safe": traffic_safe,
    "traffic-dark": traffic_dark,
    "traffic-overlap": traffic_overlap,
}
