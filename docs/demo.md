# Demonstration script

About five minutes if read at a presentation pace. No recording is stored in this repository. Type the commands from the repository root in the core virtual environment (`python -m pip install .`). Jupyter is not required for this script.

## Commands to type

```bash
python -m bdd_smc list-models
python -m bdd_smc check mutex-safe --engine both
python -m bdd_smc check mutex-unsafe --engine explicit
python -m bdd_smc check mutex-unsafe --engine symbolic
python -m bdd_smc check mutex-unsafe --engine both
python -m bdd_smc check traffic-safe --engine both
python -m bdd_smc check traffic-dark --engine symbolic
python -m bdd_smc check railroad-textbook --engine symbolic
python -m bdd_smc check railroad-corrected --engine both
python -m bdd_smc check traffic-history-safe --engine both
python -m bdd_smc check traffic-history-unsafe --engine both
python -m bdd_smc check auth-history-safe --engine both
python -m bdd_smc check auth-history-unsafe --engine both
```

Leave the plots on screen from the committed files, or open them while speaking:

- `experiments/results/toggle_runtime.png`
- `experiments/results/toggle_reachable_nodes.png`

Do not re-run the full benchmark during the talk unless you have time after the narration. The quoted medians are the ones in `experiments/toggle.md`.

## Narration

This checker decides one safety question. Given a finite Boolean transition system, is the invariant “never enter a bad state” true of every execution that starts in an initial state? The property is `G NOT Bad`. Two engines answer it from the same guarded-command model.

The first command lists the named fixtures. The ones for this demo are `mutex-safe` and `mutex-unsafe`.

`mutex-safe` is two processes. A state is a pair of Booleans: whether each process is in its critical section. The bad state is both of them in at once. Four commands move a process in or out, and only when the other is out. I run both engines together.

The first line is `PASS`. The symbolic checker built the initial state, the bad predicate, and the transition relation as decision diagrams, then computed the states reachable in any number of steps. That reachable set does not include the bad state, so the verdict is pass. A passing check has no trace. The next line is `Engines agree: YES`. The explicit checker did the same search by breadth-first enumeration of concrete states, without diagrams. Agreement means the two implementations of the guarded commands found the same verdict and the same reached states. OxiDD performed the diagram operations. This project wrote the compilation, the forward image, and the explicit search.

The unsafe fixture keeps that model and adds one command that can step into the bad state from a state that is already reachable. I run the explicit engine alone: `FAIL`, and no path. Then the symbolic engine alone. It prints `FAIL` and one shortest symbolic trace, rebuilt from the cumulative reachable layers and a backward preimage, not from the breadth-first search:

```text
FAIL
(0, 0) -> (1, 0) -> (1, 1)
```

Then both engines together: `FAIL`, `Engines agree: YES`, and the same trace. A reachable bad state is a failure for both engines. The explicit runtime, if we were timing it, would be the breadth-first search only. A symbolic run times compilation of the initial condition, `Bad`, and the transition relation in one interval, times the fixed-point iteration through the verdict in another interval, and also records an independent total from the start of compilation through the verdict. Those three numbers are not one measurement printed three ways. The trace is a separate step after the verdict.

The same checker also runs four Milestone 7 models. These are project guarded-command encodings. The textbook does not draw these commands, and the corrected railroad is a project edit, not a textbook figure.

`traffic-safe` is the one-lamp cycle. Both engines print `PASS` and agree. `traffic-dark` keeps that cycle and adds one command from green to every lamp off. The symbolic engine prints `FAIL` and a one-step trace, green on to all lamps off:

```text
FAIL
(0, 0, 1) -> (0, 0, 0)
```

`railroad-textbook` encodes the repository transcription of Figure 2.16. It is not the textbook graph itself. The symbolic engine prints `FAIL`. The printed bits are the unsafe prefix `(far, 0, up) -> (near, 1, up) -> (in, 1, up)`:

```text
FAIL
(0, 0, 0, 0, 1) -> (0, 1, 0, 1, 1) -> (1, 0, 0, 1, 1)
```

`railroad-corrected` is the project edit of that encoding. It still lets a train cross with the gate down, and it drops the short unsafe entry. Both engines print `PASS` and agree. A passing check has no trace. `traffic-overlap` is the red-and-yellow fault. It stays in the README and the tests; this talk does not run it.

The last four commands check compiled products, not the plants alone. The printed line is still a raw Boolean tuple. Plant bits come first. Two monitor bits follow. The full legend is `docs/monitor_safety.md`.

`traffic-history-safe` is the green, yellow, red cycle beside a monitor that remembers whether the previous color was yellow. Both engines print `PASS` and agree. No trace. `traffic-history-unsafe` adds a green-to-red shortcut. The lamps are still exactly one color at a time, which is why the old one-lamp invariant would pass. The product fails. Five bits: `red`, `yellow`, `green`, then `traffic_b0`, `traffic_b1`. State 0 of the monitor is `(0, 0)` (`NO_PREVIOUS_YELLOW`). State 2 is `(0, 1)` (`BAD`).

```text
FAIL
Engines agree: YES
(0, 0, 1, 0, 0) -> (1, 0, 0, 0, 1)
```

Read that as green with no previous yellow, then red with the monitor in `BAD`. Red was not immediately preceded by yellow (Example 3.23, printed pp. 112–113). The product construction is Definition 4.16 (printed p. 165). Regular safety becomes the invariant “the monitor is never in `BAD`” (Theorem 4.19, printed p. 167, and Algorithm 5, printed p. 169). A bad prefix is Definition 3.22 (printed p. 112).

`auth-history-safe` is a PIN, then a later withdrawal. Both engines print `PASS` and agree. `auth-history-unsafe` withdraws while `pin_ok` is still false. Four bits: `pin_ok`, `withdraw`, then `pin_b0`, `pin_b1`. `NOT_AUTHENTICATED` is `(0, 0)`. `BAD` is `(0, 1)`.

```text
FAIL
Engines agree: YES
(0, 0, 0, 0) -> (0, 1, 0, 1)
```

Read that as idle and not authenticated, then a withdrawal with the monitor in `BAD`. This PIN rule is a project monitor. It is not the unbounded coin balance of Example 4.15 (printed p. 163).

Say the limits in one sentence: deterministic monitors only, no LTL translation, no unbounded coin balance, and the product grows with the monitor states, the observation patterns, and the plant commands. The Boolean encoding is Section 6.7 (printed pp. 381–421). This checker still reaches forward. The textbook’s symbolic image is mostly a backward preimage.

The plots are from `toggle_n`, a different model, measured earlier and committed. Each of `n` bits can flip. Every valuation is reachable, so every recorded verdict is `FAIL`, and the finished reachable diagram is the constant true function: one node, from 16 states up to 4096. The runtime plot compares the documented totals. Explicit time is lower at the two smaller sizes; symbolic time is lower at the three larger sizes. The node plot stays flat. That flat line is the size of the answer after the iteration finishes. It is not a receipt for a cheap iteration, and it is not a claim that symbolic checking wins on every model. Only the interleaved variable order was measured. The write-up of those boundaries is `experiments/toggle.md`, and the algorithm on the mutex example is `docs/algorithm_explained.md`.
