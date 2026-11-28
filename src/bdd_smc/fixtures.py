"""Named models the CLI can list and check.

The false-initial model stays a test helper and is not registered here.
"""

from __future__ import annotations

from bdd_smc.auth_history import (
    auth_history_safe,
    auth_history_unsafe,
    pin_history_monitor,
)
from bdd_smc.expressions import And, Const, Expr, Not, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.monitor_fixtures import (
    red_preceded_by_yellow,
    traffic_history_safe,
    traffic_history_unsafe,
)
from bdd_smc.monitor_product import build_monitored_product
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


_RAILROAD_VARIABLES = ("train_b0", "train_b1", "ctl_b0", "ctl_b1", "gate_up")

# Project bit codes for the Figure 2.16 transcription. The textbook does not
# draw these guarded commands or this five-bit encoding.
_TRAIN_CODE = {"far": (0, 0), "near": (0, 1), "in": (1, 0)}
_CONTROLLER_CODE = {0: (0, 0), 1: (0, 1), 2: (1, 0), 3: (1, 1)}

# One row of reference/RAILROAD_FIGURE_2_16_TRANSITIONS.md. The initial-state marker is
# not a row.
_TEXTBOOK_RAILROAD_ROWS: tuple[tuple[tuple[str, int, str], str, tuple[str, int, str]], ...] = (
    (("far", 0, "up"), "approach", ("near", 1, "up")),
    (("near", 1, "up"), "lower", ("near", 2, "down")),
    (("near", 1, "up"), "enter", ("in", 1, "up")),
    (("near", 2, "down"), "enter", ("in", 2, "down")),
    (("in", 1, "up"), "lower", ("in", 2, "down")),
    (("in", 1, "up"), "exit", ("far", 1, "up")),
    (("in", 2, "down"), "exit", ("far", 3, "down")),
    (("far", 1, "up"), "approach", ("near", 1, "up")),
    (("far", 1, "up"), "lower", ("far", 2, "down")),
    (("far", 2, "down"), "approach", ("near", 2, "down")),
    (("far", 3, "down"), "raise", ("far", 0, "up")),
    (("far", 3, "down"), "approach", ("near", 3, "down")),
    (("near", 3, "down"), "enter", ("in", 3, "down")),
    (("near", 3, "down"), "raise", ("near", 0, "up")),
    (("in", 3, "down"), "exit", ("far", 3, "down")),
    (("near", 0, "up"), "enter", ("in", 0, "up")),
    (("in", 0, "up"), "exit", ("far", 0, "up")),
)

# Project edit of the transcription. These three rows are not a textbook figure.
_CORRECTED_RAILROAD_OMITTED: frozenset[
    tuple[tuple[str, int, str], str, tuple[str, int, str]]
] = frozenset(
    {
        (("near", 1, "up"), "enter", ("in", 1, "up")),
        (("near", 3, "down"), "raise", ("near", 0, "up")),
        (("near", 0, "up"), "enter", ("in", 0, "up")),
    }
)


def _railroad_bits(state: tuple[str, int, str]) -> tuple[int, ...]:
    train, controller, gate = state
    train_bits = _TRAIN_CODE[train]
    controller_bits = _CONTROLLER_CODE[controller]
    gate_bit = 1 if gate == "up" else 0
    return (*train_bits, *controller_bits, gate_bit)


def _railroad_literal(name: str, bit: int) -> Expr:
    variable = Var(name)
    return variable if bit else Not(variable)


def _railroad_guard(bits: tuple[int, ...]) -> Expr:
    return _conjunction(
        tuple(
            _railroad_literal(name, bit)
            for name, bit in zip(_RAILROAD_VARIABLES, bits, strict=True)
        )
    )


def _railroad_updates(bits: tuple[int, ...]) -> dict[str, Expr]:
    return {
        name: Const(bool(bit)) for name, bit in zip(_RAILROAD_VARIABLES, bits, strict=True)
    }


def _railroad_commands(
    rows: tuple[tuple[tuple[str, int, str], str, tuple[str, int, str]], ...],
) -> tuple[GuardedCommand, ...]:
    commands = []
    for source, action, target in rows:
        train, controller, gate = source
        commands.append(
            GuardedCommand(
                name=f"{action}_{train}_{controller}_{gate}",
                guard=_railroad_guard(_railroad_bits(source)),
                updates=_railroad_updates(_railroad_bits(target)),
            )
        )
    return tuple(commands)


def _railroad_model(name: str, commands: tuple[GuardedCommand, ...]) -> Model:
    return Model(
        name=name,
        variables=_RAILROAD_VARIABLES,
        initial=_railroad_guard(_railroad_bits(("far", 0, "up"))),
        bad=_conjunction(
            (Var("train_b0"), Not(Var("train_b1")), Var("gate_up"))
        ),
        commands=commands,
    )


def railroad_textbook() -> Model:
    """Figure 2.16 as a project guarded-command encoding.

    The 12 states and 17 actions are the repository transcription. The five
    bits and these commands are a project representation of that transcription,
    not syntax or a transition system drawn in the textbook. ``train`` code
    ``11`` is unused. Bad is train in and gate up. The initial state is
    ``(far, 0, up)``.
    """
    return _railroad_model(
        "railroad-textbook",
        _railroad_commands(_TEXTBOOK_RAILROAD_ROWS),
    )


def railroad_corrected() -> Model:
    """Project-defined edit of the Figure 2.16 transcription.

    Same five-bit encoding, initial state ``(far, 0, up)``, and bad predicate
    (train in and gate up) as ``railroad-textbook``. This is not a textbook
    figure. It omits exactly three transcribed transitions: enter from
    ``(near, 1, up)`` to ``(in, 1, up)``, raise from ``(near, 3, down)`` to
    ``(near, 0, up)``, and enter from ``(near, 0, up)`` to ``(in, 0, up)``.
    """
    rows = tuple(
        row for row in _TEXTBOOK_RAILROAD_ROWS if row not in _CORRECTED_RAILROAD_OMITTED
    )
    return _railroad_model("railroad-corrected", _railroad_commands(rows))


def traffic_history_safe_product() -> Model:
    """Compiled product: green-yellow-red cycle with the yellow-before-red monitor."""
    return build_monitored_product(traffic_history_safe(), red_preceded_by_yellow()).model


def traffic_history_unsafe_product() -> Model:
    """Compiled product: the same cycle plus a green-to-red shortcut."""
    return build_monitored_product(traffic_history_unsafe(), red_preceded_by_yellow()).model


def auth_history_safe_product() -> Model:
    """Compiled product: pin_ok, then a later withdrawal."""
    return build_monitored_product(auth_history_safe(), pin_history_monitor()).model


def auth_history_unsafe_product() -> Model:
    """Compiled product: withdrawal with no earlier pin_ok."""
    return build_monitored_product(auth_history_unsafe(), pin_history_monitor()).model


NAMED_MODELS = {
    "mutex-safe": mutex_safe,
    "mutex-unsafe": mutex_unsafe,
    "traffic-safe": traffic_safe,
    "traffic-dark": traffic_dark,
    "traffic-overlap": traffic_overlap,
    "railroad-textbook": railroad_textbook,
    "railroad-corrected": railroad_corrected,
    "traffic-history-safe": traffic_history_safe_product,
    "traffic-history-unsafe": traffic_history_unsafe_product,
    "auth-history-safe": auth_history_safe_product,
    "auth-history-unsafe": auth_history_unsafe_product,
}
