# M7 Specification — Textbook-Based Invariant Safety Case Studies

**Status:** Draft for `/grill-me` review, then `/to-spec` / issue-based implementation  
**Repository destination:** `specs/M7_SPEC.md`  
**Project:** BDD-Based Symbolic Model Checking for Safety Properties  
**Prerequisite:** M1–M6 completed, tests passing  
**Authoritative existing contract:** `SPEC.md` and the existing Python `Model` / `GuardedCommand` / checking API  
**Textbook provenance:** `docs/TEXTBOOK_REFERENCES_M7_M8.md`  
**M8 dependency:** M7 must be complete before M8 begins.

## 0. Purpose and boundary

**Goal:** Demonstrate the current **generic invariant checker** on systems other than mutual exclusion, with textbook-grounded case studies: (1) a three-phase traffic signal and (2) a railroad crossing.

Deliver real `Model` instances accepted without special cases by the **existing** `explicit.check`, `symbolic.check`, `cross_check`, and `shortest_counterexample` functions.

M7 adds **models, focused tests, CLI fixture registration, and documentation only**. No LTL translator, NFA/monitor construction, new BDD algorithms, GUI, benchmark remeasurement, or rewriting M1–M6.

**Acceptance claim:** Different models with genuinely different state and transition structures are checked by exactly the same BDD fixed-point algorithm.

## 1. Source mapping and fidelity requirements

1. **Traffic:** *Principles of Model Checking*, Example 3.23, printed pp. **112–113**. The source separately describes (a) at least one lamp on and (b) no two lamps on. M7 checks their conjunction, **exactly one lamp on**. Its safe/faulty transition relations are **our explicit project models**, not an exact source diagram.
2. **Railroad:** Example 2.30, printed pp. **51–54**; Figure 2.15 (component TSs), Figure 2.16 (composite TS). The source has an unsafe execution:
   ```text
   (far, 0, up) --approach--> (near, 1, up)
                 --enter--> (in, 1, up) [BAD]
   ```
   The source system includes concurrency/interleaving and handshaking. Reconstruct its finite global transition relation using the figures, **or** explicitly label and justify an abstraction. Do not claim an abstracted model is an exact reproduction.
3. **Verifier:** Section 3.3.1, printed pp. **107–110**, and Section 6.7, printed pp. **381–421**. State safety is decided by reachable `Bad` states; our engine uses **forward** BDD reachability.
4. **Do not conflate traffic examples:** The German traffic-light case in Example 4.18 (pp. 165–166) includes a simultaneous physical red+yellow phase. It is **not** the M7 exactly-one-lamp model.

No textbook PDF or copyrighted figure is to be committed to the public repository.

## 2. Existing repository contracts (do not redesign)

As verified against the M1–M6 repository:

```python
@dataclass(frozen=True)
class GuardedCommand:
    name: str
    guard: Expr
    updates: dict[str, Expr]

@dataclass(frozen=True)
class Model:
    name: str
    variables: tuple[str, ...]
    initial: Expr
    bad: Expr
    commands: tuple[GuardedCommand, ...]
```

`Expr` is exactly `Const`, `Var`, `Not`, `And`, `Or`, `Xor` (compose them; do not introduce an ad hoc string-expression evaluator).

- Guards read **current-state** variables.
- All assignments in a command are **simultaneous**, reading the old state.
- Unassigned variables retain their old values.
- When no command is enabled, the existing model semantics adds a **stutter self-loop**.
- Nondeterministic choice among enabled commands must remain possible.
- `shortest_counterexample(model)` must be BDD-derived; BFS is a **testing oracle** only.
- Extend `NAMED_MODELS` / the existing CLI routing rather than dispatching based on `model.name` in the checker.

## 3. Case study A: three-lamp traffic signal

### 3.1 State representation

Use Boolean variables in this exact public order:

```text
("red", "yellow", "green")
```

`1` means that lamp is lit. All eight Boolean assignments are possible encodings, so invalid signal combinations are **representable**, not silently excluded from the state space.

```text
AtLeastOne = red OR yellow OR green
AtMostOne  = NOT(red AND yellow)
             AND NOT(red AND green)
             AND NOT(yellow AND green)
Bad       = NOT(AtLeastOne AND AtMostOne)
```

`AtLeastOne`/`AtMostOne` are the textbook's separate invariants. `Bad` combines them to check `G NOT Bad` using the existing checker.

### 3.2 Required fixtures

Implement the following model factories; keep `Bad` identical across them:

| Model name | Initial state | Required transitions | Expected |
|---|---|---|---|
| `traffic-safe` | green only | deterministic cycle `green -> yellow -> red -> green` | `PASS` |
| `traffic-dark` | green only | safe-cycle transitions **plus** an enabled faulty transition from green to **all lamps off** | `FAIL` |
| `traffic-overlap` | green only | safe-cycle transitions **plus** an enabled faulty transition from green to **red and yellow on** | `FAIL` |

The unsafe models deliberately retain the safe transition so the new fault is represented as a **nondeterministic** choice. Each faulty transition updates **all affected lamps simultaneously**. Only reachable states determine the result. Do not hardcode result strings in fixtures or the checker.

### 3.3 Acceptance tests

- `traffic-safe` reaches exactly the three one-hot states and no forbidden state.
- `traffic-dark` reaches a zero-light state from the initial state; it is identified as `Bad`.
- `traffic-overlap` reaches a multi-light state from the initial state; it is identified as `Bad`.
- Each unsafe model has a valid **one-transition** counterexample (the initially green state is not bad).
- For every fixture, `explicit.check` and `symbolic.check` return the same verdict and exact reachable set when compared through `cross_check`.
- Tests independently validate the truth table for `Bad` on all eight assignments.
- No new code path in the checker depends on the string `traffic`.

## 4. Case study B: railroad crossing

### 4.1 Source states and desired invariant

From Example 2.30 and Figure 2.15:

```text
Train location: far | near | in
Controller location: 0 | 1 | 2 | 3
Gate location: up | down
```

Initial state:

```text
(far, 0, up)
```

State safety requirement:

```text
Bad = (train == in) AND (gate == up)
```

Suggested finite Boolean encoding (new helper functions may build equality predicates):

| Semantic quantity | Boolean bits | Suggested codes |
|---|---|---|
| Train | `train_b0`, `train_b1` | `far=00`, `near=01`, `in=10`; `11` invalid/unreachable |
| Controller | `ctl_b0`, `ctl_b1` | numeric controller states `0=00`, `1=01`, `2=10`, `3=11` |
| Gate | `gate_up` | `0=down`, `1=up` |

This totals **5 Boolean state variables**, with at most 32 encoded assignments. Invalid train encoding must be unreachable from the specified initial state and correct transitions, or explicitly excluded through guards; do not silently identify it with a real train location.

### 4.2 Faithful reconstruction workflow (required before implementation)

1. Inspect the source diagrams Figure 2.15 and **especially Figure 2.16**.
2. Record a **source-derived table** listing every transition of the reachable global TS (source, action, target). Treat the figure as authoritative. Retain source-action labels in documentation/command names where feasible; the existing checker itself need not add action labels.
3. Decide and document how the handshaking/interleaving in the textbook is represented as guarded commands. A direct encoding of the global composite TS is acceptable. If any transitions are omitted or changed, identify them as an abstraction and state which conclusions it preserves.
4. Ensure the three-state unsafe prefix above is reachable; the expected **shortest** route to `Bad` is two transitions if no other bad state is reached sooner.
5. Use the very same state encoding and `Bad` formula in the corrected variant.

**Do not** fabricate a transition table from incomplete recollection. If the source diagram is not available to the implementer, pause *that source-reconstruction step* and flag it. The file `docs/TEXTBOOK_REFERENCES_M7_M8.md` supplies pinpoint references, not a full transcription of Figure 2.16.

### 4.3 Required fixtures

| Model name | Meaning | Expected |
|---|---|---|
| `railroad-textbook` | Reconstructed **unsafe** source example, with any faithful/abstracted differences documented | `FAIL` |
| `railroad-corrected` | **Project-defined** modified safe controller | `PASS` |

For `railroad-corrected`, use a **meaningful control restriction**, such as preventing a train from entering when the gate is up and preventing an unsafe gate raise while the train occupies the crossing. Do not merely replace `Bad` with false or hide the unsafe state. Preserve at least one genuine crossing cycle involving a train entering with the gate down and exiting later.

The correction is **not** a claim that the textbook original is safe, nor a verification of quantitative closing times.

### 4.4 Acceptance tests

- Reproduce the source's explicitly described unsafe prefix, and check each step against `model.successors`.
- The first state satisfies `initial` and the last satisfies `Bad`.
- The source model's symbolic and explicit verdicts are `FAIL`; its symbolic counterexample is legal and shortest (independent BFS distance oracle).
- The corrected model's symbolic and explicit verdicts are `PASS`, the reachable `Bad` set is empty, and there is no counterexample.
- The corrected system can reach at least one **train=in, gate=down** state from the initial state; otherwise it is vacuously safe through a disabled crossing.
- For both models, compare the exact reachable sets via `cross_check` (they are small).
- Explicitly check that illegal train encoding `11` cannot be reached.
- Verify the corrected variant differs by **transitions**, not by changing the interpretation of state variables or `Bad`.
- State in docs if product automaton `Train || Gate || Controller` was flattened into guarded commands rather than built as a compositional engine.

## 5. Required code organization

Recommended additions (adapt names only if consistent with repository conventions):

```text
src/bdd_smc/textbook_fixtures.py   # model builders; optional AST helpers
src/bdd_smc/fixtures.py            # register named models in NAMED_MODELS
src/bdd_smc/cli.py                 # ideally unchanged; existing registry drives CLI

tests/test_traffic_case_study.py
tests/test_railroad_case_study.py

docs/textbook_case_studies.md      # reference -> model semantics -> observed results
notebooks/walkthrough.ipynb        # optional small extra demo cells; refresh saved outputs if changed
```

No code is required in `symbolic.py`, `explicit.py`, `cross_check.py`, or `model.py` unless a documented, independent correctness defect is found. Preserve `experiments/results/toggle.csv`, metadata, plots and benchmark algorithm.

## 6. CLI/demo acceptance

After registration, `python -m bdd_smc list-models` must include:

```text
traffic-safe
traffic-dark
traffic-overlap
railroad-textbook
railroad-corrected
```

For each fixture, `python -m bdd_smc check <name> --engine both` must show a genuine checker result and the existing cross-check report; unsafe models must show valid symbolic counterexamples according to existing CLI behavior.

Document the state-variable order, decode raw bit tuples in an accompanying table, and show at least **one human-readable trace** for a non-mutex model. Do not imply that different display strings change the checker semantics.

## 7. Regression and completion gate

**Required tests:**

1. Source-specific fixture validation.
2. Model-state decoding and Bad truth tables.
3. Explicit and symbolic reachable-state set equality.
4. PASS/FAIL and shortest symbolic counterexample legality.
5. Nondeterministic fault transition still present.
6. Smoke CLI `list-models` and `check ... --engine both`.
7. Full existing suite passes, including M1–M6 and benchmarks' unit tests.
8. OxiDD API usage remains confined to the existing backend.

**Required report after implementation:** Changed files; exact test command and real result; source-to-model deviations; one output for each named fixture; outstanding limitations. Update README/demo only with **observed** values, not assumed values.

## 8. Definition of done

- [ ] Source reference note is present and cited.
- [ ] Three traffic fixtures with correct distinct pass/fail behavior.
- [ ] Unsafe railroad example matches the required source prefix, with reconstruction/abstraction disclosed.
- [ ] Safe railroad repair remains operational and is not safety-by-disabling-everything.
- [ ] BDD and explicit reachable sets match on all added models.
- [ ] Invalid bit encodings do not leak into reachable railroad states.
- [ ] All unsafe models yield legal shortest symbolic counterexamples.
- [ ] Generic checker core unchanged.
- [ ] CLI registration, documentation, and tests completed.
- [ ] Full tests actually run and pass; commit/merge completed.

## 9. Agent workflow

1. Read `SPEC.md`, `BDD_THEORY_NOTES.md`, and `docs/TEXTBOOK_REFERENCES_M7_M8.md`.
2. Use `/grill-me` **only for real unresolved choices** (especially railroad source reconstruction and exact variant behavior). Do not repeatedly ask about already-defined defaults.
3. Create/review an implementation issue/spec with `/to-spec`, reconciling it with this document; **this file is the milestone baseline**, not permission to silently override `SPEC.md`.
4. Implement M7 in small tested steps.
5. Merge M7 only after source fidelity review and acceptance tests; **do not start M8 early**.

**Implementation priority:** Correct model semantics and independent test oracles are more valuable than an elaborate visualization or extra case studies.
