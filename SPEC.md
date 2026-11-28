# Specification: BDD-Based Symbolic Model Checking for Safety Properties

**Status:** Implementation-ready project specification (MVP first)  
**Target editor/agent:** Cursor Editor with Grok  
**Primary language:** Python 3.11+  
**BDD engine:** OxiDD Python bindings (initial target: `oxidd==0.13.0`, subject to a working local installation)  
**Project type:** University coursework in Specification and Verification / Model Checking  
**Last drafted:** 2026-11-26

---

## 0. Instructions to the Coding Agent (READ FIRST)

You are implementing a **small but genuine symbolic safety model checker**, not just a BDD visualizer or a wrapper that prints predetermined answers.

1. **Follow this specification as the source of truth.** Implement the mandatory MVP before optional features. Do not expand the scope to general LTL-to-automata, CTL, GUI frameworks, or a homemade BDD library.
2. **Use OxiDD** as the BDD backend, as recommended by the course professor. Implement the transition-system semantics, symbolic image computation, fixed-point reachability, safety checking, explicit-state reference algorithm, and experiments in this repository.
3. **Verify OxiDD's Python API against the installed version before using it.** Some example code discussed earlier was illustrative and has NOT been executed or validated. In particular, verify manager creation, constants, variables, existential quantification, *simultaneous* substitution/variable renaming, function equality, satisfiability, and node counting. Never invent an API or silently switch to another BDD library. Record the installed OxiDD version and verified methods in `docs/oxidd_api_notes.md`.
4. **Start with a minimal API smoke test** and make it pass before writing the model checker. If installation or a required API is unavailable, explain the exact blocker, document the verified facts, and stop that step rather than supplying fake runnable code.
5. **Use one authoritative transition-system definition for both engines.** The explicit BFS and symbolic BDD checker must not use independently hardcoded models with potentially different semantics.
6. **Make every line explainable.** Prefer simple, documented, typed Python modules over clever optimizations. The professor may ask what a line does or how to modify it.
7. **Execute tests after each milestone.** Do not mark a task completed without a passing command and real output. Preserve failing test output while diagnosing problems.
8. **Be precise in claims.** BDDs can compactly represent large state sets, but may perform worse for some models/variable orders. Benchmark; do not claim universal superiority.
9. **Work incrementally.** Implement Milestone 0, then Milestone 1, etc. At the end of each milestone report (a) files changed, (b) tests run and results, (c) the algorithm implemented, (d) outstanding limitations. Do not ask the user to approve every trivial step.

### Professor's constraints

The professor accepted the topic, strongly recommended `https://oxidd.net/`, and allowed any resources including AI **provided the student understands all code well enough to answer detailed questions about specific lines and modifications**. Keep that explainability requirement central to all architecture and documentation decisions.

---

## 1. Project Objective

**Title:** BDD-Based Symbolic Model Checking for Safety Properties

Build a reproducible Python command-line tool that:

1. Accepts a small, formally defined finite-state transition system (TS) over Boolean state variables.
2. Represents its initial states, transition relation, and bad states as Boolean functions using OxiDD BDDs.
3. Computes the reachable-state set via **forward symbolic reachability** and a **least fixed-point iteration**.
4. Decides the invariant safety property **`G !Bad`**, where `Bad` is a Boolean predicate of the current state.
5. Independently checks small models using an **explicit-state breadth-first search (BFS)** derived from the **same** TS definition.
6. Demonstrates a correct and an intentionally faulty mutual-exclusion model.
7. Evaluates performance and representation size on a scalable family of TS models, reporting actual measurements.
8. Is documented, tested, runnable, and demonstrable in a short presentation video.

### Success definition

The project is done when (i) correct results are obtained for known examples, (ii) symbolic and explicit checkers agree on all tractable test cases, (iii) there is a reproducible benchmark with clearly labeled metrics and limitations, and (iv) a reader can understand the implementation from the README, comments, and a short explanatory notebook/document.

### Non-goals for MVP

- Arbitrary LTL parsing or LTL-to-NBA translation.
- Full CTL/LTL model checking.
- Concurrent or distributed processing.
- Implementing ROBDD internals, unique tables, or an ITE engine from scratch.
- Parsing a new modeling language or creating a full graphical UI.
- Automated variable reordering (optional comparison of **fixed** variable orders is permissible later).
- Counterexample trace generation (optional extension; not required for the first completed MVP).

---

## 2. Formal Model and Semantics

### 2.1 Finite transition system

A transition system is **TS = (S, I, T)** where:

- `S`: valuations of `n` named Boolean state variables; `|S| = 2^n`.
- `I ⊆ S`: initial states, represented by Boolean predicate `I(x)`.
- `T ⊆ S × S`: transition relation, represented by Boolean predicate `T(x, x')`.
- `Bad ⊆ S`: forbidden states, represented by Boolean predicate `Bad(x)`.

`x = (x_1, ..., x_n)` is the current-state vector, and `x' = (x'_1, ..., x'_n)` is an entirely separate vector of next-state variables.

A Boolean predicate evaluates to true (`1`) precisely for the states in its represented set.

### 2.2 Property supported

Verify the invariant safety formula:

```text
G NOT Bad
```

For the finite-state models in scope, this holds iff `Reach ∩ Bad = ∅`. A violation exists iff **at least one bad state is reachable**. In Boolean/BDD form:

```text
violating_states = reachable AND bad
PASS iff violating_states is identically FALSE
FAIL iff violating_states is satisfiable
```

This project supports Boolean *state predicates* under `G !Bad`, not arbitrary safety-language specifications or arbitrary LTL formulas.

### 2.3 Model authoring: shared guarded-command representation

Avoid independently specifying BDD formulas and explicit transition adjacency lists. Instead define a tiny **Python DSL / typed AST** that compiles to either BDD operations or direct Boolean evaluation.

**Mandatory minimal AST:**

- `Const(value: bool)`
- `Var(name: str)` (current-state variables only)
- `Not(expr)`
- `And(lhs, rhs)`
- `Or(lhs, rhs)`
- `Xor(lhs, rhs)`

Optional convenience constructors/operators may be added, provided the AST remains explicit and testable. Boolean constants must be actual booleans; no Python `eval()` or `exec()` and no ad hoc formula parser are required.

**Model representation:**

```text
Model:
  name: str
  variables: tuple[str, ...]
  initial: Expr          # predicate of current state
  bad: Expr              # predicate of current state
  commands: tuple[GuardedCommand, ...]

GuardedCommand:
  name: str
  guard: Expr            # predicate of current state
  updates: dict[str, Expr]  # simultaneous next-state assignments
```

**Guarded-command semantics:**

- A command is enabled in state `s` iff its guard evaluates to true in `s`.
- Every enabled command offers one possible successor (nondeterministic choice across commands).
- Assignments are **simultaneous**: all right-hand-side expressions are evaluated in the **old** state `s`, never in a partially updated state.
- Variables not assigned in `updates` are unchanged (frame condition).
- If no command is enabled, add a **stuttering self-loop** `s -> s` so the transition relation is total. Implement this identically in both engines; document why it is harmless for reachability and consistent with infinite-path `G` semantics.
- An empty command list thus yields only self-loops.
- Validate duplicate names, unknown variables, invalid update targets, and malformed expressions early.

**Symbolic compilation of one command** with guard `g(x)` and update expression `u_k(x)` for each variable `k`:

```text
T_command(x, x') = g(x) AND AND_k (x'_k IFF u_k(x))
```

For an unassigned variable `k`, take `u_k(x) = x_k`. Encode `a IFF b` as `NOT (a XOR b)` if a direct equivalence operation is unavailable.

The full transition relation is the OR of all command relations, plus the stuttering transition restricted to states where **all guards are false**:

```text
no_command_enabled(x) = AND_i NOT guard_i(x)
T_stutter(x, x') = no_command_enabled(x) AND AND_k (x'_k IFF x_k)
T(x, x') = (OR_i T_command_i(x, x')) OR T_stutter(x, x')
```

Use the appropriate `TRUE` identity for empty conjunction and `FALSE` identity for empty disjunction.

**Testing obligation:** For small `n`, enumerate all pairs `(s, t)` and confirm that the BDD for `T(x,x')` agrees with guarded-command stepping at each pair.

---

## 3. Symbolic Reachability Algorithm (Core of the Project)

### 3.1 Initialization

Construct OxiDD Boolean functions `initial`, `transition`, and `bad` from the model. Declare current and next variables in one manager. Default variable order must be **interleaved**:

```text
x_0, x_0_next, x_1, x_1_next, ...
```

Preserve an explicit mapping between each current variable and its next-variable counterpart; do not depend on parsing variable names in the algorithm.

### 3.2 Symbolic one-step image

For a BDD `R(x)` representing a set of currently reachable states:

```text
joint(x, x') = R(x) AND T(x, x')
post_prime(x') = EXISTS x_0 ... EXISTS x_(n-1) : joint(x, x')
post(x) = simultaneously_rename_x_prime_to_x(post_prime)
```

**Critical correctness constraints:**

- Existentially quantify **all and only current-state variables**, not next-state variables.
- Rename every next-state variable to its paired current-state variable **simultaneously**; avoid accidental sequential substitutions/collisions.
- The image must be computed as BDD operations; enumerating states to calculate `post` invalidates the symbolic implementation.
- Encapsulate quantification and renaming behind a tested OxiDD adapter, because exact Python API signatures may change between versions.

### 3.3 Least fixed point

Use the explicit algorithm:

```python
reachable = initial
iterations = 0
while True:
    successors = symbolic_post(reachable, transition)
    updated = reachable | successors
    if updated == reachable:
        break
    reachable = updated
    iterations += 1
```

An implementation may use additional frontiers or cache optimizations **only after** the straightforward version is correct. Fixed-point equality compares Boolean functions within the **same OxiDD manager**.

**Expected invariants to test:**

- `initial` is a subset of `reachable` in every iteration.
- `reachable` is monotonically nondecreasing.
- At termination, `Post(reachable)` is a subset of `reachable`.
- Results are independent of iteration bookkeeping and variable names.

### 3.4 Model-checking result

Expose a structured result containing at minimum:

```text
model_name
result: PASS | FAIL
iterations
runtime_seconds  (wall clock from the start of compilation through the verdict)
compile_seconds          (transition BDD and compiled initial and bad conditions)
fixed_point_seconds      (iteration through the verdict)
reachable_bdd_node_count (if the installed OxiDD API supports it)
reachable_state_count   (if an exact supported method is available)
backend: symbolic
```

`runtime_seconds` is its own `time.perf_counter` interval. It is not the sum of `compile_seconds` and `fixed_point_seconds`. That clock covers compilation plus the fixed point. The explicit checker's `runtime_seconds` covers BFS only. The two clocks have different boundaries and are not the same measurement.

If `reachable_state_count` requires counting satisfying assignments, count **only current-state variables**. Do not accidentally count the next-state variables as independent dimensions; verify a small example manually. If exact counting is unavailable, omit the metric or report it as unavailable instead of inventing it.

Safety checking:

```text
is_unsafe = satisfiable(reachable AND bad)
result = FAIL if is_unsafe else PASS
```

The checker must not rely on predefined expected outcomes.

---

## 4. Independent Explicit-State Reference Checker

Implement BFS in pure Python using the **same** `Model` and AST semantics:

1. Enumerate initial states for small `n` by evaluating `initial`.
2. Use a queue and `visited` set of immutable bit tuples or compact integers.
3. Generate successors by evaluating enabled guarded commands and applying simultaneous updates.
4. Use a self-loop when no command is enabled.
5. Check `bad` for every reached state.
6. Return the full reachable set, verdict, and runtime for tractable models.

**Do not** construct an explicit transition graph by querying the symbolic BDD implementation: the reference must be independent.

Add a documented cutoff (e.g. `max_explicit_states` or `max_n`) so a benchmark does not accidentally allocate enormous explicit state sets. If the cutoff is reached, report `SKIPPED_LIMIT`, never `PASS`. The cutoff limits how many states are retained. Finding the initial states still evaluates the initial predicate on assignments of the `n` variables and may examine all `2^n` assignments.

`runtime_seconds` is the elapsed time of the explicit check itself, measured with `time.perf_counter`. It covers BFS only: initial-state enumeration and the search. It does not include BDD compilation. Every result, including `SKIPPED_LIMIT`, carries this time. This clock and the symbolic clock (compilation plus the fixed point) have different boundaries and are not the same measurement.

Use integer/tuple encoding consistently; document the bit order. Compare entire reached state sets for small models, not merely PASS/FAIL.

---

## 5. Mandatory Model Fixtures

### 5.1 Safe mutual exclusion

Variables: `p`, `q`.

- `p = 1`: process 1 is in its critical section.
- `q = 1`: process 2 is in its critical section.
- Initial state: `p=0, q=0`.
- Bad state: `p AND q` (both in the critical section).

Commands:

| Name | Guard | Update |
|---|---|---|
| enter_p | `NOT p AND NOT q` | `p := TRUE` |
| exit_p | `p AND NOT q` | `p := FALSE` |
| enter_q | `NOT p AND NOT q` | `q := TRUE` |
| exit_q | `NOT p AND q` | `q := FALSE` |

Unassigned variables retain their old values. In `11` there is no enabled command, so the global deadlock rule gives it a self-loop, but that state is unreachable from `00`.

**Expected:** reachable states `{00,10,01}`, `PASS`.

### 5.2 Unsafe mutual exclusion

Same model **plus**:

| Name | Guard | Update |
|---|---|---|
| buggy_enter_q | `p AND NOT q` | `q := TRUE` |

**Expected:** reachable states `{00,10,01,11}`, `FAIL`; one valid violating trace is `00 -> 10 -> 11`.

Optional trace output may be added later, but its absence does not change the required FAIL verdict.

### 5.3 Parameterized `toggle_n` benchmark model

For `n >= 1`, variables `b_0, ..., b_(n-1)`:

- Initial state: all bits false.
- For each `k`, one unconditionally enabled command toggles exactly bit `b_k` (`b_k := NOT b_k`); all other bits unchanged.
- Choose a documented bad predicate (e.g. all bits true); do not confuse benchmark workload with the property verdict.
- All `2^n` states are reachable; state-set BDD can be very compact after reaching the fixed point.

**Crucial caveat:** This model intentionally favors succinct final reachable-state representation. It does **not** demonstrate a universal speed or memory advantage of symbolic model checking. The transition relation and intermediate BDDs may still be costly. State that limitation explicitly.

### 5.4 Optional additional example

After the required fixtures pass, add one structural contrast model (e.g. a saturating counter or bounded protocol) that does **not** simply reach all Boolean valuations. Aim to study how reachable-set shape and transition structure affect BDD size. This is optional, not a blocker for MVP completion.

### 5.5 Milestone 7 case studies

M7 keeps the same `Model`, guarded-command semantics, and BDD checker. It adds textbook-grounded fixtures and registers them as ordinary named models. The full baseline is the closed [Milestone 7 specification](https://github.com/hirouva/ua-specification-and-verification/issues/69).

**Traffic light.** Variables, in order, are `red`, `yellow`, `green`. A lit lamp is `1`. The bad predicate is the negation of exactly one lamp on. The safe cycle and the faulty variants (dark, overlap) are project models. They are not a claim that Example 3.23 or Example 4.18 is reproduced as a diagram. Example 4.18, with a simultaneous red-and-yellow phase, is a different traffic example and is not this model.

**Railroad crossing.** Encode the textbook composite transition system from Example 2.30 and Figure 2.16 with five Boolean variables: two for the train, two for the controller, and one for the gate. The unsafe textbook prefix reaches a bad state in two transitions. A corrected variant removes the three transitions that make that prefix possible. Implicit stutter, when no command is enabled, stays the existing model rule.

Both studies are checked by the existing explicit checker, symbolic checker, cross-check, and shortest symbolic counterexample. No checker branch depends on the model name.

### 5.6 Milestone 8 regular safety

M8 checks history-dependent regular safety by building a product model and reusing the invariant checker. It does not turn `symbolic.check` into an LTL checker. The full baseline is the closed [Milestone 8 specification](https://github.com/hirouva/ua-specification-and-verification/issues/70).

A plant is an ordinary `Model`. A finite monitor is a total deterministic transition table over a finite set of named states, a finite tuple of Boolean observations of the plant, and a set of absorbing bad monitor states. The public transition table accepts either a mapping or an iterable of `(key, destination)` pairs. A repeated key in a pair iterable is rejected. A mapping cannot reveal keys already overwritten when it was built.

The product is an ordinary `Model`:

- The initial observation of each plant initial state is consumed once. The monitor's pre-observation state is not an extra time step.
- Each plant command updates the monitor from the observation of the successor state. Observation predicates are evaluated by substituting the command's simultaneous updates.
- When no plant command is enabled, the existing implicit stutter is kept and the monitor still observes the stuttered state.
- A monitor bad state, or the plant's own bad predicate, is a bad product state.
- Generated product command names are `c{i}__q{state}__{bits}`. The index `i` is the plant command's position, and the synthetic stutter takes the next index. Names do not depend on the plant command's own name.

Required monitored products: a traffic-light history property (every red phase is immediately preceded by yellow) and an authentication property (withdrawal is allowed only after a successful PIN earlier in the history). Both have a safe and an unsafe plant. The symbolic fixed-point and counterexample algorithms stay unchanged.

---

## 6. OxiDD API Integration Strategy

**Version target:** start with `oxidd==0.13.0`; the PyPI project page for that version is `https://pypi.org/project/oxidd/0.13.0/`. The specific API availability/signatures **must be confirmed locally**, because this document was prepared without successfully executing OxiDD.

Read:

- Official project: https://oxidd.net/
- Repository: https://github.com/OxiDD/oxidd
- Python getting started: https://oxidd.net/api/python/dev/getting-started.html
- Python API: browse from the OxiDD site or inspect `help(oxidd.bdd)` in the installed environment.

Before building the full checker, make and execute `tests/test_oxidd_smoke.py` to verify:

1. Import and instantiate a BDD manager with a reasonable node/cache budget.
2. Create two Boolean variables and TRUE/FALSE functions.
3. Compute `a AND b`, `NOT a`, and `a OR b`; verify satisfiability and equality on small cases.
4. Existentially quantify `a` from `a AND b`, and verify the result equals `b`.
5. Replace a next-state variable `a_next` with `a` in `a_next AND b`, and verify the result equals `a AND b`.
6. Verify node counting or document that it is unavailable in the selected API.
7. Confirm that the quantification method accepts the documented representation of a variable set (some BDD APIs use a Boolean cube; **do not assume** the argument form).

Provide a thin adapter `bdd_backend.py` exporting operations such as:

```text
create_manager(variable_order)
var(name)
const(bool)
conjoin(a, b)
disjoin(a, b)
negate(a)
exists_current_variables(function, current_variable_names)
rename_next_to_current(function, next_to_current_map)
is_false(function)
is_satisfiable(function)
node_count(function)  # optional if supported
```

The rest of the application should not depend on low-level OxiDD API details. Do not silently fall back to using `dd`, PyEDA, explicit state enumeration, or a different library.

---

## 7. Repository Structure

Use the smallest maintainable structure close to this:

```text
bdd-symbolic-model-checker/
├── SPEC.md                         # This specification
├── README.md                       # Motivation, usage, theory, results
├── pyproject.toml                  # Python package, pinned dependencies, CLI
├── src/
│   └── bdd_smc/
│       ├── __init__.py
│       ├── expressions.py          # Boolean AST + evaluator + BDD compiler
│       ├── models.py               # Model, GuardedCommand, validation, fixtures
│       ├── bdd_backend.py          # Tested OxiDD adapter
│       ├── symbolic.py             # Transition BDD and fixed-point reachability
│       ├── explicit.py             # Independent BFS
│       ├── checker.py              # Safety verdict + result data
│       ├── benchmark.py            # Reproducible measurements
│       └── cli.py                  # argparse interface
├── tests/
│   ├── test_oxidd_smoke.py
│   ├── test_expressions.py
│   ├── test_transitions.py
│   ├── test_symbolic_post.py
│   ├── test_reachability.py
│   └── test_cli.py
├── docs/
│   ├── oxidd_api_notes.md
│   └── algorithm_explained.md
├── experiments/
│   └── results/                   # Generated CSV/plots; note provenance
└── notebooks/                     # Optional explanation/analysis notebook
```

Avoid large frameworks or premature abstractions. `argparse` suffices; a web UI is not needed.

### CLI contract (mandatory)

Support commands equivalent to:

```bash
python -m bdd_smc list-models
python -m bdd_smc check mutex-safe --engine both
python -m bdd_smc check mutex-unsafe --engine both
python -m bdd_smc check toggle-4 --engine both
python -m bdd_smc benchmark toggle --sizes 4,6,8,10 --out experiments/results/toggle.csv
python -m pytest -q
```

Use `src/bdd_smc/__main__.py` or an installed console-script entrypoint to make the commands actually work. `--engine both` must compare verdicts and reached states (subject to explicit cutoff) and report disagreement as a failure rather than masking it. If a command encounters a real API/runtime error, exit nonzero with a diagnostic.

### Example check output (illustrative format; not a claimed measured run)

```text
Model: mutex-unsafe
Property: G NOT (p AND q)
Symbolic result: FAIL
Explicit result: FAIL
Reachable states: 4
Engines agree: YES
```

---

## 8. Tests and Acceptance Criteria

### A. Boolean AST semantics

- Truth tables for `Const`, `Var`, `Not`, `And`, `Or`, `Xor` match Python boolean evaluation.
- Compiling AST to OxiDD BDD yields equivalent truth tables on small expressions.
- Unknown variable references and duplicate variable names raise clear errors.

### B. Transition semantics

- Simultaneous assignments work (e.g. swapping two Boolean variables).
- Unassigned variables are unchanged.
- Two enabled commands produce two nondeterministic successor choices.
- Deadlocked states stutter exactly when no command is enabled.
- For small `n`, symbolic `T(s,t)` and explicit successor relation agree **for every pair** of Boolean valuations.

### C. Symbolic image

- `Post({00}) = {10,01}` for the safe mutual-exclusion fixture (with the stated commands).
- Existential quantification does not leave current-state variables in `Post`.
- Renaming produces a function of current-state variables only.
- `Post(∅) = ∅`.
- The implementation computes Post symbolically, with no state enumeration in `symbolic.py`.

### D. Fixed point and safety

- Safe mutex: exactly `{00,01,10}`; PASS.
- Unsafe mutex: exactly `{00,01,10,11}`; FAIL.
- `toggle_n` reaches `2^n` states for small `n` and reaches a fixed point.
- Initial set `FALSE` reaches no states and yields PASS regardless of bad predicate.
- Every returned reachable set contains `I` and is closed under `Post`.
- For a fixed set of seeded small random models, compare complete reached-state sets and verdicts between BFS and symbolic algorithms.
- Termination is achieved from the fixed-point equality test, not a hardcoded number of iterations.

### E. Reliability / regression

- `pytest -q` succeeds on a fresh documented environment.
- CLI safe/unsafe commands work and emit expected verdicts.
- Benchmark CSV rows contain model name, size, engine, verdict, runtime, measurement units, and explicit skip reason (if any).
- CLI exits nonzero on model validation errors, engine disagreement, missing dependencies, or unexpected internal errors.
- The repository contains no fabricated experimental results.

---

## 9. Benchmark Plan and Scientific Integrity

For parameterized models, try `n = 4, 6, 8, 10, 12`, increasing only while runtime and memory remain reasonable. Treat these as starting values, not guaranteed feasible sizes.

**Collect separately where possible:**

- Model creation/BDD compilation wall-clock time.
- Reachability wall-clock time (separate from compilation).
- End-to-end model-checking time.
- Explicit visited-state count.
- Reachable-set BDD node count (if available).
- Peak BDD node count or manager node metric (if available; clearly distinguished from final function node count).
- Process peak RSS (optional; use isolated subprocesses so native Rust allocations count).
- Number of symbolic fixed-point iterations.
- Final PASS/FAIL and equality vs reference for tested sizes.

Use `time.perf_counter()` for timing. If using memory tools, explain their scope: `tracemalloc` alone does not capture all native allocations, while process RSS includes more than just BDD memory.

Do not compare an efficient symbolic transition representation against an accidentally inefficient explicit oracle. The explicit checker should generate successors from guarded commands rather than scan all `2^n` candidate next states for every visited state. Separate compilation from query time so readers know what is being compared.

Record hardware/OS, Python version, OxiDD version, benchmark repetitions, limits, and whether runs were warmed up. Use multiple runs when practical; report median or per-run values, not handpicked best cases.

**Interpretation requirements:**

- Explain the distinction between number of reachable states, final BDD nodes, transition BDD nodes, and intermediate BDD growth.
- Explain that ROBDD size is sensitive to variable ordering and function structure.
- Distinguish memory/time measurements from theoretical complexity.
- Acknowledge that `toggle_n` is a favorable compact-reachable-set example; do not generalize its results to all systems.
- If a benchmark fails or hits a resource limit, report it rather than omitting the run.

Optional extension: compare two **fixed** variable orders (interleaved vs all-current-then-all-next) with separate fresh managers, keeping semantics identical.

---

## 10. Milestone-by-Milestone Implementation Plan

### M0 — Environment, smoke test, documentation

- [ ] Create package scaffolding, `pyproject.toml`, README skeleton, test harness.
- [ ] Install/pin OxiDD, verify Python API methods in running code.
- [ ] Write `test_oxidd_smoke.py` for Boolean operations, existential quantification, substitution, equality, and satisfiability.
- [ ] Document verified signatures, runtime/platform, and any limitations.

**Exit criterion:** A working local OxiDD smoke test with non-fabricated console output.

### M1 — Formal model and independent explicit reference

- [ ] Implement Boolean expression AST and evaluator.
- [ ] Implement guarded-command `Model`, validation, simultaneous updates, deadlock stuttering.
- [ ] Implement safe/unsafe mutex fixtures and BFS.
- [ ] Test expected reachable sets and verdicts without depending on OxiDD.

**Exit criterion:** Reference BFS correctly handles both mutex fixtures.

### M2 — Symbolic compilation and image operation

- [ ] Compile AST expressions to OxiDD functions.
- [ ] Compile the shared guarded-command model into `T(x,x')` with frame conditions.
- [ ] Implement `exists_current_variables` and simultaneous renaming.
- [ ] Implement `symbolic_post` and exhaustive transition-relation tests for small models.

**Exit criterion:** One-step Post results agree exactly with explicit semantics.

### M3 — Fixed-point safety model checker

- [ ] Implement symbolic fixed-point reachability.
- [ ] Implement `G NOT Bad` verdict.
- [ ] Add `--engine both` checks including reached-state equality on small models.
- [ ] Add regression tests for safe, unsafe, empty initial state, and small seeded random models.

**Exit criterion:** The BDD checker is a correct, independently tested model checker.

### M4 — Parameterized experiments

- [ ] Implement `toggle_n` generation from shared guarded commands.
- [ ] Implement benchmark CSV output and reproducibility metadata.
- [ ] Run tractable sizes for BFS and BDD; verify verdicts and state counts.
- [ ] Produce at least one runtime plot and one diagram-size/state-count plot using actual measured data.
- [ ] Explain limitations and variable-order considerations.

**Exit criterion:** Reproducible results show the behavior of symbolic vs explicit checking without exaggeration.

### M5 — Submission polish

- [ ] Write README with installation, commands, theory, architecture, expected outcomes, and limitations.
- [ ] Explain the symbolic Post formula and fixed point step by step in `docs/algorithm_explained.md`.
- [ ] Run full tests from clean environment.
- [ ] Prepare a concise demo workflow and suggested 3–5 minute narration, but do not record or fabricate a video.
- [ ] Add attribution to OxiDD and references to course/textbook materials actually used.

**Exit criterion:** Clean GitHub-ready repository that can be demonstrated and defended orally.

### Optional — Counterexample

Only after M5: produce a real violating trace using symbolic layers/predecessors or the independently checked explicit algorithm (state which). Never claim a trace was produced by the symbolic engine if it came from BFS.

### M7 — Traffic light and railroad crossing

**Status:** Implemented and merged. Detailed baseline: [issue #69](https://github.com/hirouva/ua-specification-and-verification/issues/69).

- [x] Add the three-lamp traffic models, including the safe cycle and the faulty dark and overlap variants, with bad meaning not exactly one lamp on.
- [x] Add the textbook railroad crossing and a corrected variant that removes the three transitions of the unsafe prefix.
- [x] Register the models for the existing CLI and check them with the existing explicit and symbolic engines.
- [x] Keep the symbolic fixed-point and counterexample code independent of model names.

**Exit criterion:** The same invariant checker decides both case studies, and the railroad counterexample matches the textbook prefix length.

### M8 — History-dependent regular safety

**Status:** Implemented and merged. Detailed baseline: [issue #70](https://github.com/hirouva/ua-specification-and-verification/issues/70).

- [x] Accept a user-defined total deterministic finite monitor, including a mapping or a pair iterable as its transition table.
- [x] Build a product model that preserves plant nondeterminism, simultaneous updates, and implicit stutter, and that observes the initial state once and each successor state on the transition into it.
- [x] Name generated product commands by index so a plant command named `stutter` or `c0` cannot collide.
- [x] Reduce monitor violations to ordinary bad-state reachability and reuse the existing symbolic checker and shortest counterexample.
- [x] Check the traffic-light history property and the PIN-before-withdrawal property, each in a safe and an unsafe plant.

**Exit criterion:** Regular safety of those history properties is decided by the unchanged BDD invariant checker on the product model.

---

## 11. Explanations the Student Must Be Able to Give

Document these in `docs/algorithm_explained.md`, ideally with a 2-variable worked example:

1. Why a set of states can be represented as a characteristic Boolean function and then as a BDD.
2. What current-state `x` and next-state `x'` variables mean, and why they must be distinct.
3. How a guarded-command TS becomes a transition-relation BDD.
4. Why `R AND T` selects transitions whose source states are reachable.
5. Why existential quantification removes current-state variables while preserving valid destination states.
6. Why next-state variables are renamed back to current-state variables after Post.
7. Why `R_next = R OR Post(R)` is monotone, and why equality is the termination condition.
8. Why `Reach AND Bad` being unsatisfiable proves the invariant safety property.
9. How the explicit BFS implements the **same** transition semantics independently.
10. Which operations OxiDD supplies and which model-checking algorithms the project implements.
11. Why a very small final BDD does not necessarily imply low computation cost.
12. Why changing variable ordering may change the BDD node count without changing the model-checking result.

Use meaningful variable names, type hints, module-level docstrings, and concise algorithm comments. Prefer explaining the invariant behind a line over mechanically restating the syntax.

---

## 12. Sources and Attribution

- **OxiDD** (recommended by the professor): https://oxidd.net/
- OxiDD implementation and Python bindings: https://github.com/OxiDD/oxidd
- OxiDD Python package, targeted version 0.13.0: https://pypi.org/project/oxidd/0.13.0/
- OxiDD paper: N. Husung, C. Dubslaff, H. Hermanns, M. A. Köhl, *OxiDD: A Safe, Concurrent, Modular, and Performant Decision Diagram Framework in Rust*, TACAS 2024.
- Course materials on BDDs and *Principles of Model Checking* (Baier & Katoen), particularly the textbook's treatment of symbolic model checking, if consulted in implementation or documentation.

Add precise references in the final README for any further material used. Do not copy external projects wholesale without attribution.

---

## 13. First Cursor/Grok Task — DO THIS FIRST

**Task:** Implement **M0 only**.

1. Read all of `SPEC.md`.
2. Inspect the repository and establish a Python 3.11+ environment.
3. Create the minimal Python package and `pyproject.toml` with OxiDD and pytest dependencies.
4. Verify the installed OxiDD API with **executable** smoke tests for Boolean operators, exist/quantification, substitution, equality, and satisfiability. Confirm or correct any prior illustrative assumptions; document the actual signatures in `docs/oxidd_api_notes.md`.
5. Run the smoke tests and report exact results, failures, and fixes.
6. Do not implement other milestones before M0 succeeds.

**Agent behavior after M0:** Continue with M1–M5 in sequence, keeping each phase testable and reviewing all code for straightforward explanations and professor follow-up questions.
