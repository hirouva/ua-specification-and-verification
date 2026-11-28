# Railroad Crossing — Figure 2.16 Transition Transcription

**Source:** Christel Baier and Joost-Pieter Katoen, *Principles of Model Checking*, Example 2.30, **Figure 2.16, printed p. 54** (PDF page index 72 when zero-indexed). Compare Figure 2.15 on printed p. 53 for the individual component systems.

**Purpose:** Supply the exact reachable global states and action-labeled transitions shown in Figure 2.16 for **Milestone 7**. This is a transcription of the figure, **not** a new or guessed global transition system. Do not claim that the textbook uses the project's guarded-command syntax.

## State semantics

The tuple `(train, controller, gate)` has:

- `train` in `far`, `near`, `in`;
- `controller` in `0`, `1`, `2`, `3`;
- `gate` in `up`, `down`.

**Initial state:** `(far, 0, up)`.

**Bad predicate:** `(train == in) AND (gate == up)`.

## All 12 states shown in the figure

| ID | Global state |
|---|---|
| S0 | `(far, 0, up)` |
| S1 | `(near, 1, up)` |
| S2 | `(near, 2, down)` |
| S3 | `(in, 1, up)` |
| S4 | `(in, 2, down)` |
| S5 | `(far, 1, up)` |
| S6 | `(far, 2, down)` |
| S7 | `(far, 3, down)` |
| S8 | `(near, 3, down)` |
| S9 | `(in, 3, down)` |
| S10 | `(near, 0, up)` |
| S11 | `(in, 0, up)` |

## All 17 action-labeled transitions in Figure 2.16

| # | Source | Action | Target |
|---:|---|---|---|
| 1 | S0 `(far, 0, up)` | `approach` | S1 `(near, 1, up)` |
| 2 | S1 `(near, 1, up)` | `lower` | S2 `(near, 2, down)` |
| 3 | S1 `(near, 1, up)` | `enter` | S3 `(in, 1, up)` |
| 4 | S2 `(near, 2, down)` | `enter` | S4 `(in, 2, down)` |
| 5 | S3 `(in, 1, up)` | `lower` | S4 `(in, 2, down)` |
| 6 | S3 `(in, 1, up)` | `exit` | S5 `(far, 1, up)` |
| 7 | S4 `(in, 2, down)` | `exit` | S7 `(far, 3, down)` |
| 8 | S5 `(far, 1, up)` | `approach` | S1 `(near, 1, up)` |
| 9 | S5 `(far, 1, up)` | `lower` | S6 `(far, 2, down)` |
| 10 | S6 `(far, 2, down)` | `approach` | S2 `(near, 2, down)` |
| 11 | S7 `(far, 3, down)` | `raise` | S0 `(far, 0, up)` |
| 12 | S7 `(far, 3, down)` | `approach` | S8 `(near, 3, down)` |
| 13 | S8 `(near, 3, down)` | `enter` | S9 `(in, 3, down)` |
| 14 | S8 `(near, 3, down)` | `raise` | S10 `(near, 0, up)` |
| 15 | S9 `(in, 3, down)` | `exit` | S7 `(far, 3, down)` |
| 16 | S10 `(near, 0, up)` | `enter` | S11 `(in, 0, up)` |
| 17 | S11 `(in, 0, up)` | `exit` | S0 `(far, 0, up)` |

**Note:** The arrow pointing into the initial state at the top of the diagram is an **initial-state marker**, not an additional transition/self-loop.

## Required unsafe behavior

The minimum-length counterexample in the original graph has 2 transitions:

```text
(far, 0, up) --approach--> (near, 1, up)
             --enter--> (in, 1, up)  [BAD]
```

Another bad reachable state is `(in, 0, up)`, which is reached through a longer path.

## Boolean encoding for the project

Use the existing proposed 5 Boolean variables, with the ordering defined in [Milestone 7 specification](https://github.com/hirouva/ua-specification-and-verification/issues/69):

- Train: `far = 00`, `near = 01`, `in = 10`; `11` is invalid.
- Controller: `0 = 00`, `1 = 01`, `2 = 10`, `3 = 11`.
- Gate: `gate_up = 1` for `up`, `gate_up = 0` for `down`.

The row-by-row transcription above is the **semantic** transition relation; the bit-level encoding is a separate implementation choice. Ensure the source and target of each guarded command decode to the listed states. Keep invalid train encoding unreachable. Reusing one encoded guarded command per row is a simple, auditable baseline.

## Corrected model: project-defined, not textbook

The corrected crossing must be genuinely safe **and operational**. A simple modification of this flattened global graph is to forbid unsafe entry when `gate=up` and forbid unsafe gate raising while the train is near or in:

- Remove/restrict transition **3**: `S1 --enter--> S3` (`near,1,up` to `in,1,up`).
- Remove/restrict transition **14**: `S8 --raise--> S10` (`near,3,down` to `near,0,up`).
- Remove/restrict transition **16**: `S10 --enter--> S11` (`near,0,up` to `in,0,up`), even though S10 becomes unreachable from the initial state after restriction 14.

Other transitions can remain as in the source graph. This yields an operational safe route, for example:

```text
(far,0,up) --approach--> (near,1,up)
           --lower--> (near,2,down)
           --enter--> (in,2,down)
           --exit--> (far,3,down)
           --raise--> (far,0,up)
```

This correction is **a project-proposed edit to the global transition relation**, not a figure copied from the textbook. If the implementation uses a different repair, explain it and prove it passes the invariant without disabling all train crossings.

## Acceptance checks

1. From `S0`, exactly the **12** states and **17** transitions specified above are reachable in the textbook version, without extra transitions. If the project's `Model` adds implicit self-loops to deadlocks, identify their semantics explicitly; all states here have outgoing transitions.
2. All listed edges preserve their action labels in documentation, and all decoded source/target tuples match the figure.
3. The shortest textbook counterexample reaches `S3` in 2 transitions.
4. The corrected model has no reachable state where the train is `in` and gate is `up`.
5. The corrected model has an actual `near -> in -> far` train crossing with the gate down while the train is in the crossing.
6. Both the explicit and symbolic engines agree on the reachable sets and PASS/FAIL verdicts; the symbolic counterexample is checked independently.

**Scope warning:** Do not rewrite the model-checking core or treat time-abstract transition rules as a quantitative proof of crossing-control response times.
