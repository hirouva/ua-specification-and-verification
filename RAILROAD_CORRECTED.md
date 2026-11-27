# Corrected railroad crossing

`railroad-corrected` is a **project-defined edit** of the guarded-command encoding of `RAILROAD_FIGURE_2_16_TRANSITIONS.md`. It is not a figure, repair, or transition system from Baier and Katoen.

It keeps the textbook model's five-bit encoding, initial state `(far, 0, up)`, and bad predicate (train in and gate up). Every transcribed transition remains except these three, which are omitted:

| Source | Action | Target |
|---|---|---|
| `(near, 1, up)` | `enter` | `(in, 1, up)` |
| `(near, 3, down)` | `raise` | `(near, 0, up)` |
| `(near, 0, up)` | `enter` | `(in, 0, up)` |

The operational cycle `(far, 0, up) -> (near, 1, up) -> (near, 2, down) -> (in, 2, down) -> (far, 3, down) -> (far, 0, up)` stays in the model, so a train can enter and leave while the gate is down.
