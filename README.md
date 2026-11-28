# University of Antwerp - Specification and Verification (UA_2001WETFSP_2627) - Project: Symbolic safety checker

This repository is a Python implementation of BDD-based symbolic safety model checking. It uses [OxiDD](https://oxidd.net/) for binary decision diagram (BDD) operations. A BDD is a compressed representation of a Boolean function. Reachable states can be stored and updated as diagrams instead of listing every assignment.

The core checker verifies state invariants: from the initial states, every state reachable in finitely many steps stays outside a designated bad set. In temporal-logic notation that is `G NOT Bad` (“always not bad”). Finite-state monitors extend that checker to history-dependent regular safety properties. A monitor is compiled into a product transition system, and the same invariant check runs on the product. Each model can be checked by an explicit breadth-first search and by a symbolic forward reachability loop. The two engines are independent and can be compared.

OxiDD supplies the diagram operations. This repository supplies the guarded-command models, compilation into BDDs, the forward image, the least-fixed-point loop, the explicit reference search, shortest symbolic counterexamples, finite-state monitors, cross-checking, and the recorded measurements.

## Features

- Generic Boolean transition systems, written as guarded commands.
- Explicit-state verification by breadth-first search over concrete assignments.
- BDD-based symbolic reachability and safety checking on OxiDD.
- Cross-checking of the verdict and of the reached assignments.
- A shortest symbolic counterexample when the symbolic verdict is `FAIL`.
- Finite-state monitors for history-dependent regular safety properties, compiled into an ordinary product model.
- A Toggle-n performance benchmark and a reproducible safety-verification report.

## Installation

Python 3.11 or newer. The core install does not include Jupyter. Matplotlib and `oxidd==0.13.0` are part of the core dependencies because the checker and the benchmark use them.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

The walkthrough notebook is optional. Install the extra only when you want to re-execute it:

```bash
python -m pip install ".[notebook]"
```

The committed notebook already contains saved outputs, so reading [notebooks/walkthrough.ipynb](notebooks/walkthrough.ipynb) does not require that extra.

## Quick start

From the repository root, with the environment activated:

```bash
python -m bdd_smc list-models
python -m bdd_smc check mutex-unsafe --engine both
```

```text
FAIL
Engines agree: YES
(0, 0) -> (1, 0) -> (1, 1)
```

`FAIL` means the checker found a reachable bad state. It is a safety violation, not a crash or a failed test run. `PASS` means no reachable state is bad, and the command prints no counterexample. `Engines agree: YES` means the explicit search and the symbolic checker produced the same verdict and the same set of reachable assignments. With `--engine both`, a `PASS` prints the verdict and then `Engines agree: YES`. A symbolic `FAIL` also prints one shortest trace, as a sequence of Boolean assignments. The number of transitions is one less than the number of states in that line.

The textbook railroad encoding fails because the train can be in the crossing while the gate is up. The trace is the project’s five-bit encoding of `(far, 0, up) -> (near, 1, up) -> (in, 1, up)`, not a figure copied from the book:

```bash
python -m bdd_smc check railroad-textbook --engine both
```

```text
FAIL
Engines agree: YES
(0, 0, 0, 0, 1) -> (0, 1, 0, 1, 1) -> (1, 0, 0, 1, 1)
```

A history-dependent traffic model can fail even when exactly one lamp is on. Here the product reaches red without an immediately preceding yellow. The five bits are `(red, yellow, green, monitor bit 0, monitor bit 1)`:

```bash
python -m bdd_smc check traffic-history-unsafe --engine both
```

```text
FAIL
Engines agree: YES
(0, 0, 1, 0, 0) -> (1, 0, 0, 0, 1)
```

`--engine explicit` and `--engine symbolic` run one engine. `--engine explicit` prints the verdict only. `--engine symbolic` prints a shortest trace after `FAIL`.

## Supported verification examples

State invariants talk only about the current assignment. History-dependent properties also constrain the order of earlier observations. Those properties are checked by compiling a finite deterministic monitor into a product and then checking an ordinary invariant on that product. The command-line output is still a raw Boolean tuple: plant bits first, then monitor bits. Decoding is described in [docs/monitor_safety.md](docs/monitor_safety.md).

The traffic commands and the railroad bits are project guarded-command encodings. They are not textbook syntax and not a copy of a textbook figure. `railroad-textbook` encodes the repository transcription of Figure 2.16 in Baier and Katoen. `railroad-corrected` is a project edit of that encoding: it removes the short unsafe entry and the transitions that lead to the second bad state. It is not a textbook repair. A train can still cross with the gate down.

| Category | Model | Property | Result |
|---|---|---|---|
| Mutual exclusion | `mutex-safe` | The two processes are never both in the critical section. | `PASS` |
| Mutual exclusion | `mutex-unsafe` | The same mutual-exclusion invariant. One extra command can enter the bad state. | `FAIL` |
| Traffic light | `traffic-safe` | Exactly one lamp is on. | `PASS` |
| Traffic light | `traffic-dark` | Exactly one lamp is on. All lamps can be off. | `FAIL` |
| Traffic light | `traffic-overlap` | Exactly one lamp is on. Red and yellow can be on together. | `FAIL` |
| Railroad crossing | `railroad-textbook` | The train is not in the crossing while the gate is up. | `FAIL` |
| Railroad crossing | `railroad-corrected` | The same gate invariant, on the project edit. | `PASS` |
| History-dependent traffic light | `traffic-history-safe` | Red is immediately preceded by yellow. | `PASS` |
| History-dependent traffic light | `traffic-history-unsafe` | The same precedence property. The one-lamp invariant can still hold. | `FAIL` |
| PIN authentication | `auth-history-safe` | Withdrawal occurs only after an earlier successful PIN. | `PASS` |
| PIN authentication | `auth-history-unsafe` | The same authentication property. | `FAIL` |

Both engines agree on every row above. The saved table, reachable-state counts, and validated counterexamples are in [docs/verification_results.md](docs/verification_results.md).

## How it works

A model is a list of Boolean variables, an initial condition, a bad predicate, and guarded commands. Each command has a guard on the current state and an update. Variables the command does not assign stay unchanged (the frame condition).

The explicit checker explores those commands by breadth-first search. It does not build diagrams. Its reported runtime is that search only.

The symbolic checker asks OxiDD for the Boolean functions. This repository builds those functions and runs the algorithm:

1. Encode the initial condition, the bad predicate, and the transition relation over a current-state vector and a distinct next-state vector, in interleaved variable order.
2. Compute the symbolic postimage: the set of states reachable in one step from the states reached so far.
3. Iterate the least fixed point “reached so far, or reachable in one more step” until the set stops growing.
4. Intersect that set with `Bad`. The verdict is `FAIL` when the intersection is non-empty.
5. On `FAIL`, repeat the image, keep the cumulative layers, and reconstruct one shortest concrete trace by a symbolic preimage. That path is not taken from the breadth-first search.

A history-dependent regular safety property is specified by a finite deterministic monitor. The repository builds a product whose state is the plant state plus the monitor state, synchronizes the monitor with the plant’s observations, and checks `G NOT Bad` on that product with the same two engines. There is no translation from linear temporal logic.

The image, the rename from next-state variables back to current-state variables, and the fixed point are explained in [docs/algorithm_explained.md](docs/algorithm_explained.md). Monitors and the product are explained in [docs/monitor_safety.md](docs/monitor_safety.md). An executed walkthrough is in [notebooks/walkthrough.ipynb](notebooks/walkthrough.ipynb). A longer mathematical companion, with textbook section pointers, is [reference/BDD_THEORY_NOTES.md](reference/BDD_THEORY_NOTES.md).

## Experiments and results

`toggle_n` is a scalability probe, not evidence that BDDs are faster in general. It starts at the all-false vector and has one command per bit that flips that bit. Every valuation is reachable. On the committed runs the explicit total is smaller at `n` = 4 and `n` = 6, and the symbolic total is smaller at `n` = 8, 10, and 12. Those figures are this model under the interleaved variable order only.

The finished reachable BDD is the constant-true function: one node at every measured size from 16 states through 4096. A flat node count is compression of the answer. It is not evidence that the iteration was cheap. The transition relation still grows with `n`, and applying it until the fixed point is its own measured interval. Another variable order was not run. A different order can change diagram sizes during the computation. It cannot change the verdict. The finished reachable set on this model is the constant-true function under any order, so the final reachable node count stays one node.

The two clocks are not two views of one measurement. Explicit `runtime_seconds` is the breadth-first search only. Symbolic `compile_seconds` builds the initial condition, `Bad`, and the transition relation together. Symbolic `fixed_point_seconds` is the iteration through the verdict. Symbolic `runtime_seconds` is a separate total from the start of compilation through the verdict. It is not defined as the sum of the other two columns.

- Runtime plot: [experiments/results/toggle_runtime.png](experiments/results/toggle_runtime.png)
- Reachable-node plot: [experiments/results/toggle_reachable_nodes.png](experiments/results/toggle_reachable_nodes.png)
- How the medians were taken: [experiments/toggle.md](experiments/toggle.md)
- Safety verdicts and counterexamples for the named models: [docs/verification_results.md](docs/verification_results.md)

## Reproducing results and running tests

The project virtualenv (`.venv`, Python 3.11.7) ran the suite:

```bash
.venv/bin/python -m pytest -q
```

Observed result: `190 passed in 9.00s`.

Repeat the recorded Toggle-n protocol. The numbers already committed are the ones the documents quote.

```bash
python -m bdd_smc benchmark toggle --sizes 4,6,8,10,12 --out experiments/results/toggle.csv
```

Regenerate the safety CSV, the symbolic counterexamples, and the Markdown report from one run of the public checkers:

```bash
python -m bdd_smc export-safety \
  --csv experiments/results/safety-verification.csv \
  --json experiments/results/safety-counterexamples.json \
  --markdown docs/verification_results.md
```

## Limitations

The checker supports finite Boolean transition systems and state invariants, extended with finite-state monitors for regular safety properties. It is not a general linear-temporal-logic model checker. It does not verify systems with an unbounded number of states, and it does not check an unbounded coin balance. The product grows with the monitor states, the observation patterns, and the plant commands. The Toggle-n timings do not transfer to other models or variable orders.

## References

OxiDD is the decision-diagram engine:

- Site: https://oxidd.net/
- Repository: https://github.com/OxiDD/oxidd
- Python package: [`oxidd` 0.13.0 on PyPI](https://pypi.org/project/oxidd/0.13.0/)
- N. Husung, C. Dubslaff, H. Hermanns, and M. A. Köhl, *OxiDD: A Safe, Concurrent, Modular, and Performant Decision Diagram Framework in Rust*, TACAS 2024.

Christel Baier and Joost-Pieter Katoen, *Principles of Model Checking* (MIT Press, 2008). The sections used in [reference/BDD_THEORY_NOTES.md](reference/BDD_THEORY_NOTES.md), by printed page (not the PDF viewer’s page number):

- §2.1, transition systems, printed pp. 19–35
- §3.3, invariants and safety properties, printed pp. 107–119
- §4.2, regular safety and bad prefixes, as used by the monitor notes in [docs/monitor_safety.md](docs/monitor_safety.md)
- §6.7, “Symbolic CTL Model Checking,” printed pp. 381–421, including §6.7.1 (pp. 382–386), §6.7.2 (pp. 386–391), §6.7.3 (pp. 392–407), and §6.7.4 (pp. 407–421)

The textbook develops symbolic CTL mainly by backward preimage. This checker implements forward reachability for `G NOT Bad` and does not copy textbook text. Read the book from a legal copy; it is not included in this repository.
