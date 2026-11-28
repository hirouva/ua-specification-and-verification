# Theory Notes: BDD-Based Symbolic Safety Model Checking

**Companion to:** `SPEC.md`  
**Audience:** Cursor coding agent and student developer  
**Primary source:** Christel Baier and Joost-Pieter Katoen, *Principles of Model Checking* (MIT Press, 2008), **Section 6.7, “Symbolic CTL Model Checking,” printed pp. 381–421**.  
**Other relevant textbook sections:** §2.1 (transition systems, printed pp. 19–35), §3.3 (invariants and safety properties, printed pp. 107–119).  
**Source distinction:** This file summarizes the textbook in original wording and then explicitly distinguishes **our project's forward-reachability design** from the textbook's **mainly backward/preimage CTL algorithms**. It is **not** an OxiDD API reference or a replacement for `SPEC.md`.

> **Agent priority:** `SPEC.md` defines the implementation requirements. Use this document to understand and explain the mathematical operations. If an apparent conflict exists, flag it instead of silently changing scope. Validate actual OxiDD method signatures by executable smoke tests.

## 1. Why symbolic model checking?

**Textbook:** §6.7 introduction, printed pp. 381–382.

Explicit-state model checking stores or visits individual states. Symbolic model checking instead represents **sets of states** and **the transition relation** as Boolean functions (called **switching functions** in the book). BDDs are a structured way to store and manipulate these functions; they may avoid explicitly enumerating every state.

For a finite state set `S`, choose an injective encoding `enc: S -> {0,1}^n`. A set `A ⊆ S` becomes its **characteristic function** `chi_A(x)`, equal to `1` for encodings in `A`, and `0` otherwise. A transition relation becomes `Delta(x, x_next)`, whose output is `1` exactly when the state encoded by `x` can transition to the state encoded by `x_next`.

**Important:** Some bit patterns may not encode real states. The book discusses treating them as pseudo-states. In this project, start with models in which every Boolean assignment is a valid state. If later supporting restricted encodings, define validity constraints and prevent invalid states from entering initial/reachable-state sets.

## 2. Switching functions: the mathematical foundation

**Textbook:** §6.7.1, printed pp. 382–386; Notations 6.49, 6.50, 6.54, 6.55; Remark 6.53.

A switching function maps Boolean valuations to `0` or `1`.

- `f AND g`: intersection of the sets represented by `f` and `g`.
- `f OR g`: union of the represented sets.
- `NOT f`: complement, relative to the Boolean state domain.
- **Cofactor** `f|z=0` or `f|z=1`: fix the value of variable `z` and simplify the resulting Boolean function.
- **Shannon expansion:**

  ```text
  f = (NOT z AND f|z=0) OR (z AND f|z=1)
  ```

- **Existential quantification:**

  ```text
  exists z . f = f|z=0 OR f|z=1
  ```

  This removes dependence on `z`. The result is true for the remaining variables if **at least one** value of `z` makes `f` true.

- **Universal quantification** (background; not needed for the core project):

  ```text
  forall z . f = f|z=0 AND f|z=1
  ```

- **Renaming:** Replace one variable by a **different** variable in the function while preserving its truth assignments under the corresponding renaming. For state-vector operations, carefully distinguish `x` from its next-state copy `x_next`.

**Common misconception:** Existential quantification is **not** merely deleting text from a Boolean formula. It corresponds to OR-combining both possible cofactors of each quantified Boolean variable.

## 3. Transition-system encoding

**Textbook:** §6.7.2, printed pp. 386–389; Examples 6.56–6.58; Remark 6.59.

For `n` Boolean state variables, define:

```text
x      = (x1, ..., xn)                    current-state variables
x_next = (x1_next, ..., xn_next)          next-state variables
I(x)                                     initial-state predicate
Delta(x, x_next)                         transition-relation predicate
Bad(x)                                   forbidden-state predicate
```

`Delta(s, t) = 1` means that the transition `s -> t` is allowed. The relation can be nondeterministic: one current state may have multiple successors.

The textbook's Example 6.56, printed p. 387, gives a two-state relation with edges `0 -> 0`, `0 -> 1`, and `1 -> 0`, encoded as:

```text
Delta(x, x_next) = (NOT x) OR (NOT x_next)
```

It is **false** only for the missing edge `1 -> 1`.

**Construction requirement:** The symbolic checker and the explicit BFS reference must derive transitions from **one authoritative model definition**. Comparing two independently hardcoded models does not adequately validate correctness.

### Interleaving and frame conditions

Remark 6.59, printed p. 389, explains symbolic composition: in an interleaving step, one component changes and the unrelated components preserve their values. When writing `Delta`, encode these **unchanged-variable / frame conditions** explicitly. Otherwise the BDD may permit unintended transitions.

## 4. One-step image versus one-step preimage

**Textbook:** §6.7.2, printed pp. 387–391; §6.7.4, printed pp. 415–420.

This distinction is vital because the project and the textbook emphasize **opposite directions**.

### 4.1 Forward image — used by our project

Given a current-state set `R(x)`, its successor set is:

```text
Post(R)(x_next) = exists x . (R(x) AND Delta(x, x_next))
```

The result initially uses **next-state variables**. Rename `x_next -> x` (one-to-one, simultaneous renaming) before combining it with `R(x)`.

```text
PostCurrent(R)(x) = Rename_next_to_current(Post(R)(x_next))
```

**Explanation of all symbols:**

- `R`: a set of already reached current states, represented as a Boolean function.
- `Delta`: the Boolean transition relation.
- `x`: the tuple of current-state variables, quantified away.
- `x_next`: the tuple of next-state variables, retained until renaming.
- `Post`: one-step forward successor-set computation.

A practical implementation may compute the conjunction and existential abstraction in separate library operations. More sophisticated implementations fuse them into a **relational product**; implementing that fused BDD kernel is **not required**.

### 4.2 Backward preimage — emphasized in the textbook's CTL algorithm

For a target set `B(x)`, its one-step predecessor set is:

```text
Pre(B)(x) = exists x_next . (Delta(x, x_next) AND B(x_next))
```

Here, **next-state variables** are quantified away; the result remains a function of **current-state variables**.

The textbook uses repeated preimages to compute the set of states satisfying CTL reachability expressions such as `E F B` (the book writes existential path/time operators using its own notation). Algorithms 20 and 21 use symbolic fixpoint iterations for CTL satisfaction sets; the project **does not** need to implement general CTL.

| Operation | Quantify away | Retain | Interpretation |
|---|---|---|---|
| `Post(R)` | `x` | `x_next` | Where can `R` go in one step? |
| `Pre(B)` | `x_next` | `x` | Which states can reach `B` in one step? |

**Never swap `x` and `x_next` accidentally.** Such a mistake can create a plausible-looking but incorrect reachability result.

## 5. Forward least-fixed-point reachability — project adaptation

**Theory basis:** Characteristic functions and symbolic BFS in §6.7.2, printed pp. 386–391; the following **forward** formulation is an application to our `SPEC.md` design, not a claim that the book uses precisely this loop.

```text
R0 = I
R_{k+1} = R_k OR PostCurrent(R_k)
Stop when R_{k+1} == R_k
```

- `I`: all initial states.
- `R_k`: states reachable in at most `k` transitions.
- `PostCurrent`: the forward image with next variables renamed into current variables.
- `k`: the iteration index, starting at zero.

**Invariant for explaining correctness:** After iteration `k`, `R_k` contains exactly the states reachable in **at most `k` steps** from any initial state.

**Why it terminates:** The reachable sets are monotonically increasing (`R_k` is contained in `R_{k+1}`), and the state space is finite. Hence a fixed point is eventually reached. At this point no new reachable state remains.

**Helpful edge cases:**

- If `I` is empty, the reachable set stays empty and invariant checking passes vacuously.
- A terminal state has no outgoing edges; `Post` of that state is empty. Do not silently add self-loops unless the model semantics explicitly require them.
- A model may have unreachable Bad states; existence of a Bad assignment by itself does **not** imply a safety violation.

## 6. Safety-property checking: the exact scope

**Textbook context:** §3.3, printed pp. 107–119 (safety and invariants); §6.7.2, printed pp. 389–391 (symbolic reachability/CTL).

The **implemented** property class is **state-invariant safety**, not every possible safety property:

```text
G NOT Bad
```

Here `G` means "at every state along every execution" under the intended universal satisfaction of the LTL formula; `Bad(x)` is a state predicate.

After calculating the exact reachable-state set `R(x)`, check:

```text
Violation(x) = R(x) AND Bad(x)
PASS  iff Violation is identically false
FAIL  iff Violation is satisfiable
```

`FAIL` means there exists an execution prefix from an initial state to a forbidden state. `PASS` means no forbidden state is reachable in the modeled transition system.

**Logic perspective:** For the corresponding CTL state formula, this is an `AG NOT Bad` check, equivalently refuting `EF Bad`. This explains why the textbook's **backward** `EF` algorithm is relevant even though our project uses **forward** reachability.

**Do not claim:** This method alone checks arbitrary LTL, liveness, fairness, all CTL, or properties requiring an automaton construction.

## 7. Why ROBDDs work

**Textbook:** §6.7.3, printed pp. 392–407; especially Definitions 6.63–6.69 and Theorems 6.70 and 6.72.

An ordered BDD is a directed acyclic graph. Each internal node tests one Boolean variable and has a `0` branch and a `1` branch. Each terminal represents a Boolean value. Variables appear along any path according to one fixed global order.

Two important ROBDD reduction principles are:

1. **Elimination:** If both outgoing edges of a test node lead to the same child, remove that redundant test.
2. **Isomorphism:** Merge nodes with the same tested variable and the same `0` and `1` successors (and merge identical terminals).

For a **fixed variable order**, the reduced representation of a Boolean function is canonical up to graph isomorphism. This makes equivalence tests easy once the ROBDDs exist. A shared BDD manager commonly makes comparisons inexpensive by reusing nodes for identical functions.

**Project decision:** OxiDD supplies the BDD machinery. The student must understand these properties but does **not** implement the reduction engine or unique table from scratch.

## 8. Variable ordering affects memory and runtime

**Textbook:** §6.7.3, printed pp. 403–406, Example 6.73; §6.7.4, printed pp. 408–409 and Remark 6.79, printed pp. 416–418.

The size of a ROBDD can change dramatically with the variable order. The textbook gives a family of functions with a **linear-size** ROBDD under a paired/interleaved order and an **exponential-size** ROBDD under a grouped order. Therefore, BDDs are **not guaranteed** to beat explicit enumeration.

For transition relations, a useful initial variable ordering is:

```text
x1, x1_next, x2, x2_next, ..., xn, xn_next
```

This keeps corresponding current and next variables close. The textbook discusses the benefits of such interleaved orders for transition-system operations. Treat this as a **reasonable baseline**, not a universal optimum.

**Benchmarking guidance:** Record the actual order used. If experimenting with a second order, use exactly the same transition system and property, and measure BDD size and time, rather than assuming a particular order always wins.

## 9. Implementation ideas from the textbook, delegated to OxiDD

**Textbook:** §6.7.4, printed pp. 407–421.

The book describes **shared OBDDs**, in which several Boolean functions reuse the same underlying decision graph. Key implementation concepts include:

- **Unique table:** Avoids duplicate nodes with the same variable and child pair; preserves canonical structural sharing.
- **Computed table:** Memoizes intermediate results of recursive graph operations.
- **ITE (`if-then-else`):** A general primitive from which many Boolean operators can be constructed.
- **Relational product:** Combines conjunction and existential abstraction; can avoid very large intermediate BDDs in image/preimage computations.
- **Variable renaming:** Must be semantically correct even if a library's variable order is fixed.

The book's Algorithms 22–26 explain implementation techniques **inside** BDD packages. Our project **uses OxiDD** for those primitives. The student's code implements the **model-checking loop** above them.

## 10. Practical implementation and correctness checklist

Use this checklist alongside the milestones and acceptance criteria in `SPEC.md`:

- [ ] Current and next variables are disjoint and have a documented, stable mapping.
- [ ] The OxiDD Python API is checked against the actually installed version; no assumed API calls.
- [ ] `I`, `Delta`, and `Bad` have explicitly stated semantics.
- [ ] `Delta` includes frame conditions for variables that must remain unchanged.
- [ ] Forward image existentially quantifies **current** variables.
- [ ] Forward image result is correctly renamed from **next** to **current** variables.
- [ ] Fixed-point iteration stops on Boolean-function equality, not on the number of loop iterations chosen arbitrarily.
- [ ] A violation is reported only if `Reachable AND Bad` is satisfiable.
- [ ] Symbolic and explicit BFS both consume the **same** model semantics.
- [ ] Small cases compare **reachable-state sets**, not only PASS/FAIL.
- [ ] Cases cover multiple initial states, no initial states, nondeterministic transitions, dead ends, unreachable Bad states, and reachable Bad states.
- [ ] Runtime/memory comparisons use real measurements and do not generalize from one model family.
- [ ] Every reported figure identifies whether it measures the full BDD manager, one rooted BDD, explicit states, or physical process memory.

## 11. Recommended reading order and source map

| Reading | Printed pages | Why it matters |
|---|---:|---|
| §2.1: Transition Systems | 19–35 | Understand states, transitions, initial states, `Post` |
| §3.3: Safety Properties and Invariants | 107–119 | Understand which safety properties this checker implements |
| §6.7: Introduction | 381–382 | Symbolic representation of sets and transition relations |
| §6.7.1: Switching Functions | 382–386 | Characteristic functions, cofactors, existential quantification, renaming |
| §6.7.2: Encoding Transition Systems | 386–391 | `Delta`, current/next variables, symbolic predecessor reachability |
| §6.7.3: Ordered BDDs | 392–407 | ROBDD structure, reduction, canonicity, variable ordering |
| §6.7.4: ROBDD-Based Algorithms | 407–421 | Shared OBDDs, tables, ITE, renaming, relational product |

**Pagination note:** These are the **printed textbook page numbers**, which differ from the PDF viewer's physical page numbers because of front matter.

**Academic-use note:** This is an original explanatory summary with pinpoint references, not a reproduction of the textbook. Cite Baier & Katoen in the repository README and refer readers to the legally obtained textbook instead of committing the full copyrighted PDF.

## 12. What the coding agent should explain after each milestone

In the milestone summary, answer in plain language:

1. What set or transition relation does each BDD represent?
2. Why is each AND, OR, quantification, and renaming operation mathematically valid?
3. Which variables remain free after each operation?
4. How does the iteration invariant establish that the computed fixed point is exactly the reachable set?
5. What independent tests checked the result, and what was actually executed?
6. Which textbook subsection supports the concept, and which design decision is specific to this project?

**End goal:** A student should be able to answer a professor's question about any line in the core model-checking algorithm without relying on the AI agent's authority.
