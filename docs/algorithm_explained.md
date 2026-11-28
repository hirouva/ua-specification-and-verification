# Forward symbolic safety on the two-variable mutex

This note explains the check implemented in this repository. The worked example is the safe mutual-exclusion fixture `mutex-safe`: two Boolean variables, `p` and `q`, and the four guarded commands in that fixture. The longer mathematical companion is `reference/BDD_THEORY_NOTES.md`. The textbook passages behind those notes are not reproduced here.

The property is the invariant `G NOT Bad`: no execution that starts in an initial state ever enters a bad state. For the corresponding CTL reading this is `AG NOT Bad`. Baier and Katoen, *Principles of Model Checking* (MIT Press, 2008), develop symbolic CTL mainly by backward preimage (§6.7, especially the predecessor operation and the fixpoint algorithms in §6.7.2 and §6.7.4). This project does not implement that preimage loop, nor general CTL. It computes the forward reachable set and then tests whether that set meets `Bad`.

## 1. A set of states is a Boolean function, then a BDD

A state of `mutex-safe` is an assignment of the Booleans `p` and `q`. There are four states. Write them as bits `(p, q)`:

| State | Meaning in the fixture |
| --- | --- |
| `(0, 0)` | neither process is in its critical section |
| `(1, 0)` | only `p` is in |
| `(0, 1)` | only `q` is in |
| `(1, 1)` | both are in; this is the bad state |

A set `A` of these states is the same information as its characteristic function: the Boolean function that returns true exactly on the assignments in `A`. The initial set is the single state `(0, 0)`, so its characteristic function is `NOT p AND NOT q`. The bad set is the single state `(1, 1)`, so `Bad` is `p AND q`. The set of the three non-bad states is `NOT (p AND q)`.

A reduced ordered binary decision diagram (ROBDD) is a graph for one such function under one fixed variable order. Each internal node tests one variable; the two terminals are false and true. For a fixed order the reduced diagram is canonical, so two sets are equal exactly when their diagrams are the same function. OxiDD builds and reduces those diagrams. This project only chooses which functions to build.

## 2. Current variables and next variables are different vectors

One step of the model talks about a source state and a destination state at the same time. Those cannot be the same variables. If `p` meant both “`p` now” and “`p` after the command,” the formula could not say that `enter_p` changes `p` from false to true.

The compiler therefore keeps two disjoint vectors:

- current: `p`, `q`
- next: `p'`, `q'`

A transition is a Boolean function of all four. After the image is computed, the next vector is renamed back onto the current vector so the successor set can be combined with the reachable set, which lives only on `p` and `q`.

The declaration order used throughout this project is interleaved: `p`, `p'`, `q`, `q'`. Section 13 says what that choice does and does not claim.

## 3. One guarded command becomes a transition, including the frame

`mutex-safe` has four commands. Each command is enabled only when its guard is true of the current state, writes the variables named in its update, and leaves every other variable unchanged. That last constraint is the frame condition. Omitting it would allow the untouched variable to flip freely.

Take `enter_p`. The fixture says: guard `NOT p AND NOT q`, update `p := true`, and it does not mention `q`. As a relation on `(p, q, p', q')` that is:

```text
(NOT p AND NOT q) AND p' AND (q' <-> q)
```

The guard is a condition on the current state. `p'` is forced true. The biconditional is the frame: `q` is copied into `q'`. The other three commands are the same shape:

| Command | Guard on `(p, q)` | Update | Frame |
| --- | --- | --- | --- |
| `enter_p` | `NOT p AND NOT q` | `p' = true` | `q' <-> q` |
| `exit_p` | `p AND NOT q` | `p' = false` | `q' <-> q` |
| `enter_q` | `NOT p AND NOT q` | `q' = true` | `p' <-> p` |
| `exit_q` | `NOT p AND q` | `q' = false` | `p' <-> p` |

The transition relation `T` is the disjunction of these four functions. A pair of states is related exactly when at least one command is enabled in the source and produces the destination. From `(0, 0)` both `enter_p` and `enter_q` are enabled, so the successors are `(1, 0)` and `(0, 1)`. From `(1, 0)` only `exit_p` is enabled, returning to `(0, 0)`. From `(0, 1)` only `exit_q` is enabled, returning to `(0, 0)`. No command’s guard is true in `(1, 1)`, and no command writes both variables to true, so `(1, 1)` has no incoming transition from the other three states.

## 4. `R AND T` keeps transitions that start in `R`

Let `R(p, q)` be the characteristic function of the states reached so far. `T` contains every legal step in the model, including steps that start outside `R`. The conjunction

```text
R(p, q) AND T(p, q, p', q')
```

is true only for those transitions whose source satisfies `R`. On the first iteration `R` is `NOT p AND NOT q`, so the conjunction retains only the two steps out of `(0, 0)`: toward `(p', q') = (1, 0)` and toward `(0, 1)`. Steps that start at `(1, 0)` or `(0, 1)` stay in `T`, but they are excluded until a later iteration puts those sources into `R`.

## 5. Existential quantification keeps the legal destinations

The conjunction is still a function of the current variables and the next variables. The image should be a set of destination states. Existential quantification of the current variables does that. It is not an edit that deletes the letters `p` and `q` from a formula. For a Boolean function `F`,

```text
(exists p. F)(other variables) = F[p ↦ false] OR F[p ↦ true]
```

and the same clause is applied to `q`. A valuation of `(p', q')` survives exactly when there is at least one valuation of `(p, q)` that makes `R AND T` true. Those surviving valuations are the states that have a predecessor in `R`.

On the first iteration the only source is `(0, 0)`, and the two destinations above are kept. The next-state pair `(1, 1)` does not survive, because no current state in `R` steps there.

The result of this quantification is still written on `p'` and `q'`:

```text
Post(R)(p', q') = exists p, q. (R(p, q) AND T(p, q, p', q'))
```

## 6. The next variables are renamed together

`R` is a function of `p` and `q`. `Post(R)` is a function of `p'` and `q'`. They cannot be combined until they use the same variables. The rename is one simultaneous substitution

```text
p' ↦ p,  q' ↦ q
```

applied to the whole next vector in one step. Doing the two renames as a single substitution matters: a sequential replacement can capture a variable that is both a target of one rename and a source of another. After the simultaneous rename the successor set is `PostCurrent(R)(p, q)`, a set of current states, and it can be joined with `R`.

## 7. `R OR Post(R)` only grows, and equality stops the loop

The iteration is

```text
R_0 = Initial = NOT p AND NOT q
R_{k+1} = R_k OR PostCurrent(R_k)
stop when R_{k+1} = R_k
```

Disjunction only adds states, so `R_k` is a subset of `R_{k+1}`. The state space is finite, so this ascending chain cannot grow forever. When the new set equals the old set, `PostCurrent` contributed nothing outside `R_k`: every successor of a reached state is already reached. For a fixed variable order, OxiDD’s reduced diagrams are canonical, so this equality test is equality of Boolean functions, not a bound on the number of iterations chosen in advance.

On `mutex-safe` the sets are:

| `k` | States in `R_k` | Characteristic function |
| --- | --- | --- |
| 0 | `(0, 0)` | `NOT p AND NOT q` |
| 1 | `(0, 0)`, `(1, 0)`, `(0, 1)` | `NOT (p AND q)` |
| 2 | the same three states | `NOT (p AND q)` |

`R_2 = R_1`, so the loop stops. The missing state is `(1, 1)`.

## 8. After `k` growth steps the set is exactly the states within `k` steps

The invariant is: `R_k` contains precisely the states reachable from an initial state in at most `k` transitions.

`R_0` is the initial state, which is reachable in zero steps. Suppose `R_k` is exactly the states reachable in at most `k` steps. A state lies on a path of length `k+1` from the initial state if and only if it is a one-step successor of some state on a path of length `k`. `PostCurrent(R_k)` is exactly that successor set, because section 4 restricted the relation to sources in `R_k` and section 5 kept every destination that has such a source. The disjunction keeps every state that was already reachable in fewer than `k+1` steps. Therefore `R_{k+1}` is exactly the states reachable in at most `k+1` steps.

At termination, `R_k = R_{k+1}`, so the successors add nothing. The fixed point is the full reachable set: every state that appears on any finite path from the initial state, and no other state. For `mutex-safe` that set is the three states in the table above.

## 9. `Reach AND Bad` is `PASS` when unsatisfiable and `FAIL` when satisfiable

Let `Reach` be the fixed point. The violation formula is

```text
Reach(p, q) AND Bad(p, q)
```

If that function is identically false, no reachable state is bad, and the checker reports `PASS`. If some assignment satisfies it, some bad state is reachable, and the checker reports `FAIL`. A bad assignment that is not in `Reach` is not a violation. On `mutex-safe`, `Bad` is `p AND q` and `Reach` excludes that state, so the conjunction is false and the verdict is `PASS`.

The unsafe fixture keeps the same initial state, the same `Bad`, and the same four commands, and adds `buggy_enter_q` with guard `p AND NOT q` and update `q := true` (frame `p' <-> p`). From the reachable state `(1, 0)` that command steps to `(1, 1)`. Then `Reach AND Bad` is satisfiable and the verdict is `FAIL`.

## 10. A shortest trace walks backward through the cumulative layers

`FAIL` says that some bad state is reachable. It does not name a path. A separate operation, `shortest_counterexample`, rebuilds one concrete path. It does not change `check`, and it does not take the path from the explicit breadth-first search.

The forward step is the same image the checker already uses. The operation keeps every cumulative layer, not only the final reachable set:

```text
L_0 = Initial
L_{k+1} = L_k OR PostCurrent(L_k)
```

`L_k` is exactly the states reachable in at most `k` transitions, which is the invariant of section 8. The loop stops at the first layer that meets `Bad`. A state in that layer therefore has a path of `k` transitions, and no earlier layer contains a bad state, so no shorter path exists. If the initial set is already empty, or if the layers reach a fixed point without meeting `Bad`, the operation returns no trace. A `PASS` is that second case. A bad initial state is a trace of one state and zero transitions.

The walk back starts from one satisfying assignment of `L_k AND Bad`. For a concrete state `s` in layer `k`, the symbolic preimage is the set of current states that the transition relation sends to `s`. Intersecting that set with `L_{k-1}` keeps only predecessors that are themselves reachable in at most `k-1` steps. One satisfying assignment of that intersection is the previous state. Repeating this until `L_0` yields one concrete sequence. Each state is a tuple of `0` and `1` in variable order. Several legal predecessors may exist; the operation takes one of them. Any such sequence is a shortest counterexample, because every step drops exactly one layer and the forward search stopped at the earliest bad layer.

On `mutex-unsafe` one such trace is `(0, 0) → (1, 0) → (1, 1)`: two transitions, which is the shortest the guarded commands allow. The path is the result of these layers and preimages. It is not a breadth-first enumeration of concrete states.

## 11. The explicit search uses the same commands and no BDDs

The explicit checker runs a breadth-first search on concrete assignments of `p` and `q`. The start set is the satisfying assignments of the initial formula. From a reached assignment it evaluates each command’s guard; if the guard holds, it copies the assignment and applies that command’s updates. Variables the command does not write stay as they were, which is the same frame condition as in the relation `T`. A state is recorded when it is first generated, so each reachable assignment is expanded once.

No diagram is built. The reachable set is a set of tuples. The verdict is the same test as section 9: `PASS` when no reached tuple satisfies `Bad`, `FAIL` when one does. Agreement between the two checkers is an independent check of the shared guarded-command semantics, not a second implementation of OxiDD.

## 12. What OxiDD supplies, and what this project implements

OxiDD (https://oxidd.net/, repository https://github.com/OxiDD/oxidd, Python package `oxidd` 0.13.0) is the decision-diagram engine. The TACAS 2024 paper is N. Husung, C. Dubslaff, H. Hermanns, and M. A. Köhl, *OxiDD: A Safe, Concurrent, Modular, and Performant Decision Diagram Framework in Rust*. The operations this checker asks OxiDD to perform are the BDD ones: constructing variables, the Boolean connectives, existential quantification, simultaneous substitution, function equality, satisfiability, and node counts. The package also applies the reduction rules that make those diagrams canonical for the declared order. This project does not implement a unique table, a computed table, or a relational-product kernel.

What this repository implements, above that engine, is the model-checking layer: compiling each guarded command to a transition function with frame conditions, forming `T`, computing the forward image `Post` and the simultaneous rename, iterating `R OR PostCurrent(R)` until equality, and deciding `Reach AND Bad`. On `FAIL`, the same image is repeated to keep the cumulative layers, and a symbolic preimage walks one shortest concrete trace back to an initial state. The explicit breadth-first search is the reference implementation of the same commands. It is not the source of that trace.

## 13. A small reachable diagram is not a cheap iteration

`toggle_n` is a different model, used here only for this point. It has `n` bits, starts at the all-false vector, and has one command per bit whose guard is true and whose update flips that bit. Every Boolean vector is reachable, so the characteristic function of the reachable set is the constant true function. Under any variable order that function is a single terminal node. The diagram at the end can be tiny.

The iteration that builds it is not. Each round still conjoins the current reachable set with the transition relation, quantifies the current variables, renames the next variables, and joins the result back. Those intermediate diagrams, and the number of rounds, are the cost. A one-node answer does not mean the work was one node, and it does not mean symbolic search is uniformly cheaper than explicit search.

Variable order can change how many nodes those diagrams use, and how long the operations take, without changing which set is reachable and without changing whether `Reach AND Bad` is satisfiable. This project declares only the interleaved order (current variable, then its next variable, for each variable in turn) and records that order on the `toggle_n` measurements. No second order was run, so this document does not compare orders.

## Sources

The definitions of characteristic functions, current and next variables, frame conditions, image and preimage, and ROBDD canonicity follow Baier and Katoen, *Principles of Model Checking*, §2.1 (transition systems), §3.3 (safety and invariants), and §6.7.1–§6.7.4 (switching functions, symbolic encoding, ordered BDDs, and the algorithms inside a BDD package). Those sections are the ones named in `reference/BDD_THEORY_NOTES.md`. The forward loop `R OR PostCurrent(R)` for `G NOT Bad` is this project’s algorithm. The textbook’s symbolic CTL development is a backward preimage fixpoint, which this checker does not implement. The trace in section 10 uses a preimage only to walk back through layers that the forward image already built.
