# M8 Specification — History-Dependent Regular Safety with Finite Monitors and BDDs

**Status:** Draft for `/grill-me` review and subsequent `/to-spec` implementation issue  
**Repository destination:** `M8_SPEC.md`  
**Depends on:** M7 complete, tested, merged  
**Project:** BDD-Based Symbolic Model Checking for Safety Properties  
**Authoritative contracts:** `SPEC.md`, existing `Model` / `GuardedCommand` semantics, M1–M7 test suite  
**Textbook references:** `TEXTBOOK_REFERENCES_M7_M8.md`, especially §4.2.2 and §6.7.

## 0. Project objective and promised capability

Extend the existing finite-state Boolean invariant checker so it can verify **history-dependent regular safety properties specified by user-defined finite-state monitors**.

Do **not** rewrite `symbolic.check()` into a general LTL checker. Instead:

```text
Existing Boolean Transition System (plant)
   +
Reusable finite deterministic safety monitor
   ->
Product Boolean Transition System (plant state + monitor state)
   ->
Existing OxiDD BDD forward reachability / G NOT Bad checker
   ->
PASS or FAIL + existing shortest symbolic counterexample
```

**Core novelty:** The reusable product builder, observation synchronization and monitor semantics—not new BDD primitives. The original checker remains generic.

**Theoretical positioning:** The textbook's Definition 4.16 and Theorem 4.19 use an NFA for bad prefixes, then reduce regular safety verification to a product invariant. This project deliberately implements **total deterministic finite monitors** specified by the user and compiles their products to the existing `Model` AST. It does not automatically translate arbitrary LTL or regular expressions to automata.

## 1. Definitions (normative)

### 1.1 Plant

A plant is an existing `Model` containing:

```text
P = (X, I_P, T_P, Bad_P)
```

- `X`: ordered Boolean plant-state variables.
- `I_P`: initial-state Boolean predicate.
- `T_P`: transition relation induced by guarded commands and their existing implicit stutter rule.
- `Bad_P`: optional plant invariant violation predicate, kept intact in the product.

No new semantics or callback interpreter may be added to the existing AST evaluator.

### 1.2 Finite deterministic monitor

One monitor definition has:

```text
Monitor = (Q, q0, Obs, delta, F)
```

- `Q`: a **finite, nonempty**, ordered set of monitor states.
- `q0`: initial monitor state **before any system observation is consumed**.
- `Obs`: an ordered, finite list of named Boolean **observation predicates** over **plant current-state** variables.
- `delta(q, observation_bits) -> next_q`: **total, deterministic** function, defined for every `q` and every Boolean observation vector.
- `F`: set of monitor states indicating a permanent safety violation.

**Required restriction:** Once the monitor enters a state in `F`, it **remains in a bad state for all subsequent observations**. Prefer one absorbing `BAD` sink for textbook examples. This is appropriate for bad-prefix monitoring and preserves the meaning of a safety violation.

An arbitrarily long execution can be processed because each time step only updates the finite state `q`. The full execution history is never stored in the product state.

**Do not confuse:**

- unbounded **trace length**: allowed;
- finite **monitor memory**: required for each monitor;
- user-selected fixed history window `k`: possible when authoring a monitor, but `k` does **not** grow without bound during verification;
- unbounded exact counters: outside scope.

The construction must not impose a global hardcoded maximum history-window length. Finite monitor size is allowed to differ from one monitor to another.

### 1.3 Observation semantics and temporal order

For plant state `s`, compute the observation vector `obs(s)` by evaluating the monitor's Boolean predicates in the declared order.

**Consume the initial observation once:**

```text
q_init(s0) = delta(q0, obs(s0))
Product initial: (s0, q_init(s0)), for every s0 in I_P
```

**Consume each subsequent target-state observation once:**

```text
(s, q) -> (t, delta(q, obs(t)))
  if and only if s -> t is a legal plant transition
```

Do **not** update the monitor using `obs(s)` at the product transition; `obs(s)` was already consumed upon entering product state `(s,q)`. Do **not** postpone observing the initial state until the first transition.

**Product safety:**

```text
Bad_product(s,q) = Bad_P(s) OR (q in F)
```

A product trace projected onto the plant coordinates must be a legal plant trace of the **same length**. An initially violating observation yields a **one-state** product counterexample.

### 1.4 Finite Boolean encoding

Choose a stable injective binary encoding of monitor state identifiers into `ceil(log2(|Q|))` bits, with at least one bit if the current implementation requires nonempty variable tuples. Prefix/namespace these bits to avoid collisions with plant variable names.

Unused bit patterns must be unreachable from product initial states and transitions; do not map them silently onto valid states. Document the chosen encoding and project-state tuple order.

An optional metadata object can expose the mapping from code to monitor state for display and test assertions. The existing `Model` itself need not be modified.

## 2. Recommended public Python API (propose before implementation)

Keep the API simple, typed, immutable where practical, and explainable. A reasonable contract is:

```python
@dataclass(frozen=True)
class FiniteMonitor:
    name: str
    states: tuple[str, ...]
    initial_state: str
    observations: tuple[tuple[str, Expr], ...]
    transitions: Mapping[tuple[str, tuple[int, ...]], str]
    bad_states: frozenset[str]

@dataclass(frozen=True)
class ProductResult:
    model: Model
    plant_variables: tuple[str, ...]
    monitor_variables: tuple[str, ...]
    monitor_state_codes: Mapping[str, tuple[int, ...]]


def build_monitored_product(plant: Model, monitor: FiniteMonitor) -> ProductResult:
    ...
```

This API is the **settled public contract** from the M8 review. Do not silently break `Model`, existing engine return types, or CLI APIs.

### 2.1 Settled encoding and presentation

- Encode state `i` in `states` as the binary of `i` using `max(1, ceil(log2(|Q|)))` bits, least-significant bit first.
- Name those bits `{monitor.name}_b0`, `{monitor.name}_b1`, and so on. Reject the monitor if any of those names is already a plant variable.
- Product `Model.variables` is the plant variables, in their original order, followed by the monitor bits.
- `ProductResult.monitor_state_codes` maps each monitor state name to that bit tuple. Decoding is the inverse on codes that appear in the map. Unused codes are not mapped onto a monitor state and must be unreachable from every valid product initial state and from every compiled transition.
- Encoding changes only the appended monitor coordinates. Projecting a product transition onto the plant variables yields a legal plant successor, including nondeterminism, simultaneous updates, partial updates, and implicit stutter.
- `MonitorError(ValueError)` is the only error type for a malformed monitor. `bad_states` is closed: every transition from a bad state lands in `bad_states`.
- The user supplies a total table: one next state for every state and every observation vector.
- Register `traffic-history-safe`, `traffic-history-unsafe`, `auth-history-safe`, and `auth-history-unsafe` as ordinary named models whose `Model` is already the compiled product. CLI output stays raw Boolean tuples. The plant-state, monitor-state, and bit-tuple correspondence, and the projected counterexamples for the unsafe examples, belong in the documentation and the notebook.

Validate at construction time:

- duplicate/empty state identifiers and observation names;
- missing/unknown initial or bad states;
- incomplete or nondeterministic transition table;
- wrong-length/non-Boolean observation keys;
- unknown destination states;
- observation predicates referring to undeclared plant variables;
- monitor-variable name collisions with plant variables;
- bad states whose transitions violate the absorbing-bad requirement.

Throw clear `ValueError` / `ModelError` rather than silently interpreting malformed monitors.

## 3. Product compilation to guarded commands (normative algorithm)

**Constraint:** The project uses guarded commands with *simultaneous updates evaluated from the old state*. The product must be compiled into this existing representation, without explicit enumeration of all plant states.

### 3.1 Normalizing plant stuttering

The current `Model.successors(s)` inserts a self-loop **only when no plant guard is enabled at s**.

The product compiler MUST preserve that behavior. Before composing, treat the plant's implicit stutter as an additional *synthetic plant command*:

```text
stutter_guard(s) = NOT(guard_1(s) OR ... OR guard_m(s))
stutter_updates = {}  # every plant variable retains its value
```

For zero plant commands, `stutter_guard` is true. For multiple enabled commands, no synthetic stutter is added. This exact condition avoids introducing false behavior.

**Important:** If a source-state observation repeats on an actual stutter step, the monitor observes it **again** at that next time index. This is consistent with the project's already-totalized infinite-run semantics.

### 3.2 Evaluating an observation of the **target** state symbolically

For one plant command `c` with guard `g_c(X)` and simultaneous update `U_c`:

```text
target_expr_c(x) = updates[x] if x is assigned, otherwise Var(x)
```

For each monitor observation predicate `o(X)`, construct an AST `o_after_c(X)` by **simultaneously substituting** all `Var(x)` leaves with `target_expr_c(x)`.

Do not recursively substitute inside the inserted update expressions a second time; all right-hand sides read the *old* state. This is especially important for `swap`-like simultaneous updates.

For a fixed observation vector `a`, build the Boolean guard:

```text
obs_matches_c(a, X) = AND_j (
     o_after_c_j(X)          if a[j] == 1
     NOT(o_after_c_j(X))     if a[j] == 0
)
```

### 3.3 Constructing product commands

For each plant command `c` (including synthetic stutter), each monitor state `q`, and each observation vector `a`:

```text
guard_product = g_c(X)
                AND monitor_state_equals(q)
                AND obs_matches_c(a, X)

updates_product = all plant updates from c
                  PLUS constants encoding delta(q, a) into monitor bits
```

- All updates occur simultaneously.
- Products of distinct enabled plant commands remain nondeterministic.
- The compiled transitions never change the plant's possible successor set after projection.
- The monitor part is deterministic **given the plant target observation**.
- Monitor states must be decoded correctly in tests; invalid encodings remain unreachable.
- An absorbing monitor bad state still follows the plant's legal transitions.

This method enumerates **finite monitor states and observation patterns**, not the plant's concrete state space. Its size can grow with `|Q| * 2^|Obs| * |commands|`; document this construction cost and avoid claiming that product building is free.

### 3.4 Initial product predicate and bad predicate

For each possible observation vector `a`, create a symbolic plant predicate `obs_matches_initial(a, X)` and constrain the monitor bits to `delta(q0, a)`:

```text
I_product(X,M) = I_P(X) AND OR_over_a (
    obs_matches_initial(a, X) AND monitor_state_equals(delta(q0,a))
)

Bad_product(X,M) = Bad_P(X) OR monitor_is_bad(M)
```

These are Boolean ASTs, not explicit lists of initial plant states.

The initial-monitor state `q0` is **not** itself an extra observed product time step; the initial product state already contains the monitor state after the first observation.

### 3.5 Compatibility

Use the current `Model` constructor and `GuardedCommand` class to build the product. Then:

```python
result = build_monitored_product(plant, monitor)
verdict = symbolic.check(result.model)  # existing algorithm
trace = symbolic.shortest_counterexample(result.model)
```

The product's `bad` is a pure state predicate, so the existing invariant checker works unchanged. Never hardcode monitor transitions inside `symbolic.py`.

## 4. Required example A: red must be immediately preceded by yellow

**Source:** Example 3.23, printed pp. 112-113; Example 4.14, printed p. 162; Example 4.21, pp. 168-169. These support the temporal requirement, the bad-prefix automaton, and an initially red violation.

**Property (exact semantics):**

```text
For every observation index i >= 0:
    if red(i) is true, then i > 0 and yellow(i-1) is true.
```

### 4.1 Monitor

A simple total monitor uses:

```text
Q = {NO_PREVIOUS_YELLOW, PREVIOUS_YELLOW, BAD}
q0 = NO_PREVIOUS_YELLOW
F = {BAD}
observations = (red, yellow)
```

On the **current input observation** `(red, yellow)`:

```text
if q == BAD:
    next = BAD
elif red and q != PREVIOUS_YELLOW:
    next = BAD
elif yellow:
    next = PREVIOUS_YELLOW
else:
    next = NO_PREVIOUS_YELLOW
```

This precisely checks the prior observation, including `red` at position zero. For a traffic system using exactly-one-lamp states, `red` and `yellow` cannot both be true; nevertheless, the monitor table must still be total for every Boolean observation combination.

### 4.2 Fixtures and expected behavior

Use the M7 three-lamp representation, but keep its *invariant correctness* distinct from the history property. The compliant and violating plants may both satisfy `ExactlyOne` at every state.

| Name | Plant behavior | Expected monitored verdict |
|---|---|---|
| `traffic-history-safe` | starts at green; legal cycle `green -> yellow -> red -> green` | `PASS` |
| `traffic-history-unsafe` | starts at green; contains an extra `green -> red` shortcut, preserving exactly one lit lamp | `FAIL` |
| `traffic-history-initial-red` (test-only) | initially red | `FAIL` with **one-state** trace |
| `traffic-history-empty-initial` (test-only) | no plant initial states | `PASS`, no trace |

The direct `green -> red` path shows why **invariant checking on the unmonitored plant is insufficient**: the plant may still satisfy the exactly-one-light invariant, while the **history monitor** detects the forbidden transition.

Expected shortest plant counterexample for the unsafe shortcut:

```text
green -> red  [history violation at red]
```

Do not require an arbitrary exact bit-string trace if more than one shortest trace exists; check semantic legality and length.

## 5. Required example B: whether an event has **ever** occurred

**Motivation from source:** Chapter 3, §3.3.2, printed pp. 111-112, discusses ATM withdrawal requiring a prior PIN. This example is **not** the nonregular coin-balance property of Example 4.15.

**Property chosen for the project:** A `withdraw` observation is allowed **only when a `pin_ok` observation occurred at an earlier time index**.

Required monitor states:

```text
Q = {NOT_AUTHENTICATED, AUTHENTICATED, BAD}
q0 = NOT_AUTHENTICATED
F = {BAD}
observations = (pin_ok, withdraw)
```

Transitions:

```text
if q == BAD:
    next = BAD
elif withdraw and q != AUTHENTICATED:
    next = BAD
elif pin_ok:
    next = AUTHENTICATED
else:
    next = q
```

This demonstrates a fact about **arbitrarily old history**: one bit of *semantic information* (an authentication flag) suffices even though the prior PIN event may be thousands of steps earlier. A same-step `pin_ok AND withdraw` in a previously unauthenticated state is **not** enough under the defined strict-prior semantics; document that choice.

Create at least one compliant and one violating plant, e.g. named:

```text
auth-history-safe
auth-history-unsafe
```

The plant controls event observations; no monitor code is allowed to change plant transitions in order to force a PASS. Verify a valid shortest symbolic trace in the unsafe plant.

This must use exactly the **same** generic monitor/product classes as the traffic example, not a bespoke `seen_pin` extension to `Model`.

## 6. Independent correctness validation (critical)

**Do not rely solely on both checkers agreeing on the *compiled* product.** A wrong product compiler can make both engines agree on the wrong model. Add an independent small-model **semantic oracle** based on the original plant and monitor definitions.

For small models, the oracle should:

1. Explicitly enumerate/check the plant initial states.
2. For each initial `s0`, set `q = delta(q0, obs(s0))`.
3. For each explicit plant successor `t` of `s`, set `q_next = delta(q, obs(t))`.
4. Build the reachable `(plant_state, monitor_state)` set **without** calling `build_monitored_product`.
5. Compare that set with the explicit reachable states of the compiled product after decoding monitor bits.
6. Compare the BDD reachable set, using the existing cross-check for tractable products.
7. Validate that the product's bad predicate matches `plant.bad OR q in F` on all reachable product states.

**Mandatory edge cases:**

- [ ] Compliant traffic cycle and shortcut violation.
- [ ] Initially red violation (first observation consumed exactly once).
- [ ] Empty initial-state set.
- [ ] Multiple plant initial states, only one violating.
- [ ] Nondeterministic plant successors, including one bad branch.
- [ ] Plant command with **simultaneous swap** update: verifies correct target-observation substitution.
- [ ] Plant command with partial updates (frame conditions).
- [ ] Plant with **no enabled command**: original implicit stutter is monitored correctly.
- [ ] Violation in the original plant's `bad` even if the monitor never enters `BAD`.
- [ ] Unused monitor bit code is unreachable (e.g. three states encoded in two bits).
- [ ] One monitor with a different number of states than the other.
- [ ] A run longer than the number of monitor states: test using a repeated plant cycle or explicit observation stepping, **without storing whole trace in the monitor state**.
- [ ] An event arbitrarily many steps in the past still influences the `seen PIN` monitor state.
- [ ] Malformed/incomplete monitor descriptions are rejected.

For each violating scenario:

- The symbolic product counterexample starts in a legal product initial state.
- Every consecutive product state is a legal `Model.successors()` transition.
- The last product state has `Bad_product` true.
- The projected plant-state sequence is legal in the **original plant**.
- The monitor-state sequence equals repeated application of `delta`, including the first observation.
- Its number of transitions equals an independently computed shortest bad-product-path distance for small models.
- The trace is generated by OxiDD layers/preimage, **not** copied from the oracle BFS.

For PASS, `shortest_counterexample` returns `None`.

## 7. CLI and presentation support

Register the new model fixtures in the existing CLI registry (`NAMED_MODELS`), without changing engine dispatch logic.

Suggested demonstration commands:

```bash
python -m bdd_smc list-models
python -m bdd_smc check traffic-history-safe --engine both
python -m bdd_smc check traffic-history-unsafe --engine both
python -m bdd_smc check auth-history-safe --engine both
python -m bdd_smc check auth-history-unsafe --engine both
```

- Explain that the CLI checks the **product** `Model`.
- Include a decoding legend for original plant variables and appended monitor bits.
- In `docs/monitor_safety.md` or notebook, show a **projected** product counterexample with readable traffic colors and monitor states (raw tuple output alone is not explanatory).
- Show an unsafe traffic plant whose ordinary *exactly-one-light* invariant is `PASS` while the history-augmented product is `FAIL`; this demonstrates the new capability.
- Do not change the generic `symbolic.check` or `shortest_counterexample` algorithms just to format monitor output.
- Keep existing M4 benchmark command and recorded outputs untouched. Any optional timing of monitored product verification is separate and accurately labeled.

## 8. Theory and limitations to document

Provide an original explanation with textbook pointers:

- Definition 3.22, printed p. 112: bad prefixes and history-dependent safety.
- Example 3.23, pp. 112-113: traffic temporal safety is not merely a state invariant.
- Definition 4.16, p. 165: TS × bad-prefix automaton and **initial observation** semantics.
- Theorem 4.19, p. 167, and Algorithm 5, p. 169: regular safety reduced to a product invariant.
- Section 6.7, pp. 381-421: finite Boolean encodings and BDD operations; the textbook mostly presents *backward* symbolic preimage, whereas this repository uses *forward* symbolic reachability.
- Example 4.15, p. 163: exact unbounded coin/drink counting is a **nonregular** safety property outside the finite-monitor scope.

State explicitly:

1. **Unbounded trace length is supported** with fixed finite monitor memory.
2. The size of an individual monitor is selectable at construction time, subject to practical finite limits.
3. No automatic LTL-to-monitor conversion is claimed.
4. No general NFA-to-DFA determinization is required; the public API accepts **user-specified total deterministic monitors**.
5. A bounded coin balance could be represented by finitely many Boolean variables but would be a **different bounded property/model**; it would not prove the original unbounded requirement.
6. This project's fixed-width BDD encoding does not imply that all conceivable BDD-based methods for infinite-state systems are impossible.
7. The product may be exponentially larger in the number of observation predicates if constructed by observation-pattern expansion; note this limitation.

## 9. Required code organization

Suggested incremental additions:

```text
src/bdd_smc/monitor.py           # validated finite deterministic monitor type
src/bdd_smc/monitor_product.py   # AST substitution + symbolic guarded-command product
src/bdd_smc/monitor_fixtures.py  # traffic-history and auth-history examples
src/bdd_smc/fixtures.py         # register named monitored products

tests/test_monitor_unit.py
tests/test_monitor_product.py
tests/test_monitor_semantic_oracle.py
tests/test_monitor_counterexample.py
tests/test_monitor_cli.py

docs/monitor_safety.md
notebooks/walkthrough.ipynb       # re-execute if updated
docs/demo.md                     # update for new demo
README.md                        # explain scope and commands
```

The existing checker core and OxiDD calls should be reused without modifications. If the codebase requires a narrow helper change, document the reason and add a regression test; obtain explicit review of a change to model semantics.

## 10. Development order and acceptance gate

### Phase A: Monitor definition and validation

- Implement `FiniteMonitor` and a pure-Python `step` function.
- Test table totality, bad sink, strict-prior event handling, malformed definitions.
- No BDD or CLI work yet.

### Phase B: Product construction

- Implement Boolean AST simultaneous substitution; test `swap`, partial updates, invalid encodings.
- Construct initial-state constraint with the **initial observation consumed exactly once**.
- Add synthesized plant stutter when no original command is enabled.
- Compare compiled product's concrete successors with the independent `(s,q)` semantic oracle.

### Phase C: OxiDD integration and counterexamples

- Run existing symbolic checking and `cross_check` on products.
- Verify shortest symbolic traces and projection to plant-state paths.
- Add both traffic-history and auth-history compliant/violating models.

### Phase D: CLI/docs/final regression

- Register named fixtures and document bit order.
- Update README, demo, and Jupyter walkthrough with **observed** outputs.
- Run complete test suite in OxiDD-enabled environment.
- Preserve existing Toggle-n CSV/plots and baseline behavior.

### Definition of done

- [ ] Reusable deterministic monitor, finite per-instance state set.
- [ ] Properly encoded, validated monitor states and transition table.
- [ ] Generic monitor × plant product preserving *all* plant behavior.
- [ ] Correct initial-state and target-observation synchronization.
- [ ] Explicit semantic oracle and BDD/explicit agreement on small models.
- [ ] Traffic history property tested (including initial red and shortcut).
- [ ] Independent 'ever seen PIN' history property tested.
- [ ] Invalid-monitor and stutter/simultaneous-update edge cases tested.
- [ ] Counterexamples legal, projected, and shortest; none for PASS.
- [ ] Model Checker core generic and unchanged.
- [ ] Source citations, limitations, README, demo, notebook updated.
- [ ] M1–M7 regressions plus new M8 tests pass; merge completed.

## 11. Agent workflow and review policy

1. Read `SPEC.md`, `BDD_THEORY_NOTES.md`, `TEXTBOOK_REFERENCES_M7_M8.md`, `M7_SPEC.md`, and this file.
2. Confirm M7 is merged; **do not start M8 otherwise**.
3. Use `/grill-me` for only genuinely unresolved implementation choices (e.g. representation of monitor transitions/bit names). The **initial observation rule and target-observation rule are NOT optional choices**; they follow the textbook product semantics.
4. Use `/to-spec` to turn this baseline into a detailed reviewed implementation issue before coding.
5. Implement in the phases above, keeping test oracles independent of the product builder.
6. Report changed files, command outputs, model/monitor semantics, actual passing test counts, and remaining limitations; do not fabricate results.
7. Preserve all previous milestone results. Avoid scope expansion to general LTL/NFA construction.

**Primary acceptance message for the professor:** "The checker still verifies state invariants with BDD forward reachability. For history-dependent regular safety properties, we attach a finite monitor to the system; the product's bad monitor states become an ordinary invariant. We then verify that product with the unchanged checker and reconstruct a concrete violating trace symbolically."
