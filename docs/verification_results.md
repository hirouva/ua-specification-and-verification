# Safety verification results

## Summary of verified safety properties

Each row is one named model checked by the public explicit and symbolic engines.
The safety property is the claim those engines decided.

- M1-M3: The two processes are never in the critical section at the same time.
- M7: Exactly one lamp is on.
- M7: The train is not in the crossing while the gate is up.
- M8: Red is immediately preceded by yellow.
- M8: Withdrawal occurs only after an earlier successful PIN.

## Results

| model | milestone | safety_property | explicit_verdict | symbolic_verdict | explicit_reachable_state_count | symbolic_reachable_state_count | cross_check_status | counterexample_exists | counterexample_length | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mutex-safe | M1-M3 | The two processes are never in the critical section at the same time. | PASS | PASS | 3 | 3 | AGREE | no |  |  |
| mutex-unsafe | M1-M3 | The two processes are never in the critical section at the same time. | FAIL | FAIL | 4 | 4 | AGREE | yes | 2 |  |
| traffic-safe | M7 | Exactly one lamp is on. | PASS | PASS | 3 | 3 | AGREE | no |  |  |
| traffic-dark | M7 | Exactly one lamp is on. | FAIL | FAIL | 4 | 4 | AGREE | yes | 1 |  |
| traffic-overlap | M7 | Exactly one lamp is on. | FAIL | FAIL | 4 | 4 | AGREE | yes | 1 |  |
| railroad-textbook | M7 | The train is not in the crossing while the gate is up. | FAIL | FAIL | 12 | 12 | AGREE | yes | 2 |  |
| railroad-corrected | M7 | The train is not in the crossing while the gate is up. | PASS | PASS | 7 | 7 | AGREE | no |  |  |
| traffic-history-safe | M8 | Red is immediately preceded by yellow. | PASS | PASS | 3 | 3 | AGREE | no |  |  |
| traffic-history-unsafe | M8 | Red is immediately preceded by yellow. | FAIL | FAIL | 6 | 6 | AGREE | yes | 1 |  |
| auth-history-safe | M8 | Withdrawal occurs only after an earlier successful PIN. | PASS | PASS | 4 | 4 | AGREE | no |  |  |
| auth-history-unsafe | M8 | Withdrawal occurs only after an earlier successful PIN. | FAIL | FAIL | 2 | 2 | AGREE | yes | 1 |  |

## Comparison of explicit BFS and symbolic BDD

Explicit BFS and symbolic BDD agreed on every model in this export. The explicit reachable-state count matches the symbolic reachable-state count on every row.

## Selected counterexamples

The traces below are the validated shortest symbolic counterexamples
for the unsafe mutex model, the textbook railroad model, and the unsafe
history-dependent models.

### mutex-unsafe

Length in transitions: 2.

0. p=0, q=0
1. p=1, q=0
2. p=1, q=1

### railroad-textbook

Length in transitions: 2.

0. train_b0=0, train_b1=0, ctl_b0=0, ctl_b1=0, gate_up=1
1. train_b0=0, train_b1=1, ctl_b0=0, ctl_b1=1, gate_up=1
2. train_b0=1, train_b1=0, ctl_b0=0, ctl_b1=1, gate_up=1

### traffic-history-unsafe

Length in transitions: 1.

0. red=0, yellow=0, green=1, traffic_b0=0, traffic_b1=0
1. red=1, yellow=0, green=0, traffic_b0=0, traffic_b1=1

Plant projection:
0. red=0, yellow=0, green=1
1. red=1, yellow=0, green=0

Monitor states: NO_PREVIOUS_YELLOW -> BAD

### auth-history-unsafe

Length in transitions: 1.

0. pin_ok=0, withdraw=0, pin_b0=0, pin_b1=0
1. pin_ok=0, withdraw=1, pin_b0=0, pin_b1=1

Plant projection:
0. pin_ok=0, withdraw=0
1. pin_ok=0, withdraw=1

Monitor states: NOT_AUTHENTICATED -> BAD

## Milestone 7

Milestone 7 shows the same invariant checker on different transition systems.
The traffic-light models and the railroad models are separate guarded-command
systems. Both are checked as state invariants: a bad condition on the current state.

## Milestone 8

Milestone 8 checks regular safety by compiling a finite-state monitor into a product
and then checking that product. The monitor observes the run. The bad condition on
the product is a monitor state, so the history-dependent property becomes an invariant
of the product.

## Limitations

A state invariant is a bad condition on the current state. Milestones M1–M7 check
that kind of property directly. A history-dependent regular safety property needs a
finite-state monitor: the monitor reads the run, and the checker looks for a bad
monitor state on the product. Milestone 8 is that second kind of property.

The results apply to the modeled transition systems, not necessarily to a
real-world implementation.

Every exported row finished with an agreeing verdict.
