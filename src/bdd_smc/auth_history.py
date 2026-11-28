"""Plants and the ever-seen-PIN monitor for a withdrawal history property.

A withdrawal is allowed only after pin_ok on a strictly earlier step.
Same-step pin_ok and withdraw from an unauthenticated state is a violation.
"""

from __future__ import annotations

from bdd_smc.expressions import And, Const, Expr, Not, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.monitor import FiniteMonitor

_PIN = (
    (("NOT_AUTHENTICATED", (0, 0)), "NOT_AUTHENTICATED"),
    (("NOT_AUTHENTICATED", (0, 1)), "BAD"),
    (("NOT_AUTHENTICATED", (1, 0)), "AUTHENTICATED"),
    (("NOT_AUTHENTICATED", (1, 1)), "BAD"),
    (("AUTHENTICATED", (0, 0)), "AUTHENTICATED"),
    (("AUTHENTICATED", (0, 1)), "AUTHENTICATED"),
    (("AUTHENTICATED", (1, 0)), "AUTHENTICATED"),
    (("AUTHENTICATED", (1, 1)), "AUTHENTICATED"),
    (("BAD", (0, 0)), "BAD"),
    (("BAD", (0, 1)), "BAD"),
    (("BAD", (1, 0)), "BAD"),
    (("BAD", (1, 1)), "BAD"),
)


def pin_history_monitor() -> FiniteMonitor:
    return FiniteMonitor(
        name="pin",
        states=("NOT_AUTHENTICATED", "AUTHENTICATED", "BAD"),
        initial_state="NOT_AUTHENTICATED",
        observations=(("pin_ok", Var("pin_ok")), ("withdraw", Var("withdraw"))),
        transitions=_PIN,
        bad_states=frozenset({"BAD"}),
        plant_variables=("pin_ok", "withdraw"),
    )


def _idle() -> And:
    return And(Not(Var("pin_ok")), Not(Var("withdraw")))


def auth_history_safe() -> Model:
    """PIN, then a later withdrawal. The plant never withdraws first."""
    return Model(
        name="auth-history-safe",
        variables=("pin_ok", "withdraw"),
        initial=_idle(),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="pin",
                guard=_idle(),
                updates={"pin_ok": Const(True)},
            ),
            GuardedCommand(
                name="clear_pin",
                guard=And(Var("pin_ok"), Not(Var("withdraw"))),
                updates={"pin_ok": Const(False)},
            ),
            GuardedCommand(
                name="withdraw",
                guard=And(Var("pin_ok"), Not(Var("withdraw"))),
                updates={"pin_ok": Const(False), "withdraw": Const(True)},
            ),
            GuardedCommand(
                name="done",
                guard=Var("withdraw"),
                updates={"withdraw": Const(False)},
            ),
        ),
    )


def auth_history_same_step() -> Model:
    """One command raises pin_ok and withdraw together from idle."""
    return Model(
        name="auth-history-same-step",
        variables=("pin_ok", "withdraw"),
        initial=_idle(),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="pin_and_withdraw",
                guard=_idle(),
                updates={"pin_ok": Const(True), "withdraw": Const(True)},
            ),
        ),
    )


_COUNTER = ("c0", "c1", "c2")


def _all(parts: list[Expr]) -> Expr:
    acc = parts[0]
    for part in parts[1:]:
        acc = And(acc, part)
    return acc


def _count_equals(count: int) -> Expr:
    parts: list[Expr] = []
    for bit, name in enumerate(_COUNTER):
        parts.append(Var(name) if (count >> bit) & 1 else Not(Var(name)))
    return _all(parts)


def _count_updates(count: int) -> dict[str, Expr]:
    return {
        name: Const(bool((count >> bit) & 1)) for bit, name in enumerate(_COUNTER)
    }


def auth_history_long_cycle() -> Model:
    """PIN, then more quiet steps than the monitor has states, then withdraw."""
    quiet = And(Not(Var("pin_ok")), Not(Var("withdraw")))
    commands: list[GuardedCommand] = [
        GuardedCommand(
            name="pin",
            guard=_all([_idle(), _count_equals(0)]),
            updates={"pin_ok": Const(True)},
        ),
        GuardedCommand(
            name="count_1",
            guard=_all([Var("pin_ok"), Not(Var("withdraw")), _count_equals(0)]),
            updates={"pin_ok": Const(False), **_count_updates(1)},
        ),
    ]
    for count in range(1, 4):
        commands.append(
            GuardedCommand(
                name=f"count_{count + 1}",
                guard=_all([quiet, _count_equals(count)]),
                updates=_count_updates(count + 1),
            )
        )
    commands.append(
        GuardedCommand(
            name="withdraw",
            guard=_all([quiet, _count_equals(4)]),
            updates={"withdraw": Const(True)},
        )
    )
    return Model(
        name="auth-history-long-cycle",
        variables=("pin_ok", "withdraw", *_COUNTER),
        initial=_all([_idle(), _count_equals(0)]),
        bad=Const(False),
        commands=tuple(commands),
    )


def auth_history_unsafe() -> Model:
    """Withdraw from idle, with no earlier pin_ok observation."""
    return Model(
        name="auth-history-unsafe",
        variables=("pin_ok", "withdraw"),
        initial=_idle(),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="withdraw",
                guard=_idle(),
                updates={"withdraw": Const(True)},
            ),
        ),
    )
