# Symbolic safety checker

This project decides the invariant `G NOT Bad` for a finite Boolean transition system: starting from the initial states, is every state reachable in finitely many steps still outside the bad set? The same guarded-command model can be checked by an explicit breadth-first search and by a symbolic forward reachability loop on OxiDD binary decision diagrams. The two engines are independent. When both finish, they are compared.

OxiDD supplies the diagram operations. This repository supplies compilation of guarded commands, the forward image, the least-fixed-point loop, the explicit reference search, and the `toggle_n` measurements.

## Install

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

The committed notebook already contains saved outputs, so reading `notebooks/walkthrough.ipynb` does not require that extra.

## Commands

From the repository root, with the environment activated:

```bash
python -m bdd_smc list-models
```

Mutual exclusion, one engine at a time:

```bash
python -m bdd_smc check mutex-safe --engine explicit
python -m bdd_smc check mutex-safe --engine symbolic
python -m bdd_smc check mutex-safe --engine both
python -m bdd_smc check mutex-unsafe --engine explicit
python -m bdd_smc check mutex-unsafe --engine symbolic
python -m bdd_smc check mutex-unsafe --engine both
```

`--engine both` prints the symbolic verdict and then whether the explicit and symbolic reachable sets agree. A symbolic `FAIL`, including `--engine both` when the engines agree on `FAIL`, then prints one shortest symbolic trace. A `PASS` prints the verdict only. `--engine explicit` prints the verdict only.

The recorded `toggle_n` benchmark, including the two plots written beside the CSV:

```bash
python -m bdd_smc benchmark toggle --sizes 4,6,8,10,12 --out experiments/results/toggle.csv
```

That command repeats the Milestone 4 protocol. The numbers already committed are the ones the documents quote. See `experiments/toggle.md`.

The presentation export writes the safety CSV, the symbolic counterexamples, and the Markdown report from one run of the public checkers. The report is [docs/verification_results.md](docs/verification_results.md). Regenerate all three with:

```bash
python -m bdd_smc export-safety \
  --csv experiments/results/safety-verification.csv \
  --json experiments/results/safety-counterexamples.json \
  --markdown docs/verification_results.md
```

## Architecture

A model is a list of Boolean variables, an initial condition, a bad predicate, and guarded commands. Each command has a guard on the current state and an update. Variables the command does not assign stay unchanged (the frame condition).

The explicit checker explores those commands by breadth-first search over concrete assignments. It does not build diagrams. Its reported runtime is that search only.

The symbolic checker compiles the initial condition, the bad predicate, and the transition relation into OxiDD functions over a current-state vector and a distinct next-state vector, in interleaved order. It then iterates the forward image: states reachable so far, or reachable in one more step. The loop stops when that set stops growing. The verdict is whether the reachable set meets `Bad`. On `FAIL`, a separate operation repeats that image, keeps the cumulative layers, and walks one shortest concrete trace backward by symbolic preimage. That path is not taken from the breadth-first search.

`--engine both` runs both checkers on the same model and reports agreement of the verdict and of the reached assignments.

A step-by-step account of the image, the rename from next-state variables back to current-state variables, and the fixed point is in `docs/algorithm_explained.md`. An executed walkthrough that calls the public checkers is in `notebooks/walkthrough.ipynb`. The longer mathematical companion, with textbook section pointers, is `reference/BDD_THEORY_NOTES.md`.

## Mutex verdicts

`mutex-safe` is two processes and four commands. The bad state is both processes in their critical sections. That state is not reachable, so both engines print `PASS`. A passing check has no trace. With `--engine both` the next line is `Engines agree: YES`.

`mutex-unsafe` is the same model plus one command that can enter the bad state from a reachable state. The explicit engine prints only `FAIL`. The symbolic engine prints `FAIL` and one shortest symbolic trace:

```text
FAIL
(0, 0) -> (1, 0) -> (1, 1)
```

`--engine both` prints that same `FAIL`, then `Engines agree: YES`, then the same trace. A `PASS` has no trace.

## Milestone 7 models

Five named models sit beside the mutex fixtures. The traffic commands and the railroad bits are project guarded-command encodings. They are not textbook syntax, and they are not a copy of a textbook figure.

The railroad textbook graph is Figure 2.16 of Baier and Katoen, transcribed in this repository. `railroad-textbook` is the project encoding of that transcription. `railroad-corrected` is a project edit of that encoding. It drops the short unsafe entry, the raise that exposes the second bad state, and that second unsafe entry. It is not a textbook figure. A train can still cross with the gate down.

| Model | Verdict |
|---|---|
| `traffic-safe` | `PASS` |
| `traffic-dark` | `FAIL` |
| `traffic-overlap` | `FAIL` |
| `railroad-textbook` | `FAIL` |
| `railroad-corrected` | `PASS` |

`traffic-safe` is the one-lamp cycle. `traffic-dark` reaches all lamps off in one step. `traffic-overlap` reaches red and yellow together. The textbook railroad fails on the prefix `(far, 0, up) -> (near, 1, up) -> (in, 1, up)`. The corrected model passes.

## Milestone 8 monitored products

Four more names are ordinary models in `list-models`. Each one is already the compiled product of a plant and a deterministic monitor. The CLI still prints raw Boolean tuples. The plant bits come first; the monitor bits are appended. The decoding, the projected failing traces, and the textbook pages are in `docs/monitor_safety.md`.

| Model | Verdict |
|---|---|
| `traffic-history-safe` | `PASS` |
| `traffic-history-unsafe` | `FAIL` |
| `auth-history-safe` | `PASS` |
| `auth-history-unsafe` | `FAIL` |

```bash
python -m bdd_smc check traffic-history-safe --engine both
python -m bdd_smc check traffic-history-unsafe --engine both
python -m bdd_smc check auth-history-safe --engine both
python -m bdd_smc check auth-history-unsafe --engine both
```

A passing check prints `PASS` and `Engines agree: YES`, and no trace. `traffic-history-unsafe` prints:

```text
FAIL
Engines agree: YES
(0, 0, 1, 0, 0) -> (1, 0, 0, 0, 1)
```

Those five bits are `(red, yellow, green, traffic_b0, traffic_b1)`. The projection is green with `NO_PREVIOUS_YELLOW`, then red with `BAD`. The plant behind that name still has exactly one lamp on in every reachable state, so the Milestone 7 one-lamp invariant would pass. The product fails because red was not immediately preceded by yellow (Example 3.23, printed pp. 112–113).

`auth-history-unsafe` prints:

```text
FAIL
Engines agree: YES
(0, 0, 0, 0) -> (0, 1, 0, 1)
```

Those four bits are `(pin_ok, withdraw, pin_b0, pin_b1)`. The projection is idle and `NOT_AUTHENTICATED`, then a withdrawal with `pin_ok` still false and the monitor in `BAD`.

The monitors are finite and deterministic. There is no LTL translation and no check of an unbounded coin balance (Example 4.15, printed p. 163). The product grows with the monitor states, the observation patterns, and the plant commands. Bad prefixes, the product with the initial observation, and the reduction to an invariant are Definition 3.22 (printed p. 112), Definition 4.16 (printed p. 165), and Theorem 4.19 with Algorithm 5 (printed pp. 167 and 169). Section 6.7 (printed pp. 381–421) is the finite Boolean encoding; this checker still walks forward, not by the textbook’s backward preimage.

## Timing boundaries

These names are the columns in `experiments/results/toggle.csv`. They are not two views of one clock.

- Explicit `runtime_seconds` is the breadth-first search only. Explicit rows leave `compile_seconds` and `fixed_point_seconds` empty.
- Symbolic `compile_seconds` is one interval that builds the initial condition, `Bad`, and the transition relation together.
- Symbolic `fixed_point_seconds` is the least-fixed-point iteration through the verdict, including the image steps and the final `Bad` test. It is separate from the node count of the diagram the iteration finishes with.
- Symbolic `runtime_seconds` is an independent total from the start of compilation through the verdict. It is measured on its own. It is not defined as the sum of the other two columns.

The runtime plot, `experiments/results/toggle_runtime.png`, compares those documented totals. The reachable-node plot is `experiments/results/toggle_reachable_nodes.png`. How the medians were taken is in `experiments/toggle.md`.

On the committed medians, the explicit total is smaller at `n` = 4 and `n` = 6, and the symbolic total is smaller at `n` = 8, 10, and 12. Those figures are this model under the interleaved order only.

## What `toggle_n` does not show

`toggle_n` starts at the all-false vector and has one command per bit that flips that bit. Every valuation is reachable, so the finished reachable BDD is the constant true function: one node, at every measured size from 16 states through 4096. A flat node count is compression of the answer. It is not evidence that the iteration was cheap, and it is not a claim that symbolic checking is faster on every model. The transition relation still grows with `n`, and applying it until the fixed point is its own measured interval (`fixed_point_seconds`). Another variable order was not run. A different order can change the transition-relation and intermediate diagram sizes. It cannot change the verdict. The finished reachable set on this model is the constant-true function, one terminal under any order, so the final reachable node count stays one node.

## Clean-environment check

The project virtualenv (`.venv`, Python 3.11.7) ran the suite.

```bash
.venv/bin/python -m pytest -q
```

Observed result: `175 passed in 21.02s`.

## References

OxiDD is the decision-diagram engine:

- Site: https://oxidd.net/
- Repository: https://github.com/OxiDD/oxidd
- Python package: [`oxidd` 0.13.0 on PyPI](https://pypi.org/project/oxidd/0.13.0/)
- N. Husung, C. Dubslaff, H. Hermanns, and M. A. Köhl, *OxiDD: A Safe, Concurrent, Modular, and Performant Decision Diagram Framework in Rust*, TACAS 2024.

Christel Baier and Joost-Pieter Katoen, *Principles of Model Checking* (MIT Press, 2008). The sections used in `reference/BDD_THEORY_NOTES.md`, by printed page (not the PDF viewer’s page number):

- §2.1, transition systems, printed pp. 19–35
- §3.3, invariants and safety properties, printed pp. 107–119
- §6.7, “Symbolic CTL Model Checking,” printed pp. 381–421, including §6.7.1 (pp. 382–386), §6.7.2 (pp. 386–391), §6.7.3 (pp. 392–407), and §6.7.4 (pp. 407–421)

The textbook develops symbolic CTL mainly by backward preimage. This checker implements forward reachability for `G NOT Bad` and does not copy textbook text. Read the book from a legal copy; it is not included in this repository.
