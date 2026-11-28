"""Five-bit railroad state decode shared by tests.

This maps bits to (train, controller, gate). It does not hold expected transitions.
"""

from __future__ import annotations


def decode_railroad_state(state: tuple[int, ...]) -> tuple[str, int, str]:
    train_b0, train_b1, ctl_b0, ctl_b1, gate_up = state
    train = {(0, 0): "far", (0, 1): "near", (1, 0): "in", (1, 1): "11"}[
        (train_b0, train_b1)
    ]
    controller = {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 3}[(ctl_b0, ctl_b1)]
    gate = "up" if gate_up else "down"
    return (train, controller, gate)
