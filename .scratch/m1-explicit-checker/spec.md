Status: ready-for-agent

# Milestone 1: Guarded-command models and the explicit safety checker

## Problem Statement

The OxiDD package is installed and its API has been verified, but there is still no transition system to check. A later symbolic checker will only be trustworthy if a second implementation, using ordinary Boolean evaluation and breadth-first search, can reach the safe and unsafe mutual-exclusion states from the same model. That reference does not exist yet.

## Solution

Add a small Boolean expression language and a guarded-command model, then check invariant safety with an explicit breadth-first search. States are immutable 0/1 tuples in variable order. Assignments are simultaneous, a state with no enabled command stutters, and a search that cannot finish within the configurable limit of 4096 states reports `SKIPPED_LIMIT` instead of `PASS`. The safe mutual-exclusion model passes with reachable states `(0, 0)`, `(1, 0)`, and `(0, 1)`. The unsafe model fails with all four states. This milestone does not call OxiDD.

## User Stories

1. As a student, I want Boolean expressions built as data, so that a model is not a string that the program executes.
2. As a student, I want constants, variables, negation, conjunction, disjunction, and exclusive or, so that the mutual-exclusion guards can be written directly.
3. As a student, I want a constant to be a real Boolean, so that a truth value cannot be smuggled in as text.
4. As a student, I want an expression evaluated in a concrete state, so that I can check it against ordinary Python Booleans.
5. As a student, I want unknown variable names rejected when a model is built, so that a typo fails before the search.
6. As a student, I want duplicate variable names rejected, so that a tuple position has one meaning.
7. As a student, I want a guarded command to have a name, a guard, and simultaneous updates, so that each successor has an explainable source.
8. As a student, I want duplicate command names rejected, so that fixtures stay unambiguous.
9. As a student, I want an update target that is not a model variable rejected, so that a command cannot invent a state component.
10. As a student, I want a model to name its variables, its initial predicate, its bad predicate, and its commands, so that both future engines read one definition.
11. As a student, I want the right-hand side of every assignment read in the old state, so that swapping two variables in one command actually swaps them.
12. As a student, I want a variable missing from an update to keep its old value, so that the frame condition is visible in the successor.
13. As a student, I want every enabled command to offer one successor, so that two enabled commands give two nondeterministic choices.
14. As a student, I want a state with no enabled command to stutter to itself, so that the transition relation is total and `G !Bad` still talks about infinite paths.
15. As a student, I want an empty command list to mean only self-loops, so that the deadlock rule has no special case.
16. As a student, I want the stutter rule documented as harmless for reachability, so that I can explain why an unreachable deadlock does not change the verdict.
17. As a student, I want initial states found by evaluating the initial predicate on every valuation, so that the search starts from the model rather than a hardcoded set.
18. As a student, I want reached states stored as immutable tuples of 0 and 1, so that I can read a state aloud in variable order.
19. As a student, I want tuple component `i` to be `variables[i]`, so that the notation `10` means `p=1, q=0` for the mutual-exclusion variables.
20. As a student, I want breadth-first search over those tuples, so that the reachable set does not depend on OxiDD.
21. As a student, I want `bad` evaluated on every reached state, so that the verdict is `FAIL` exactly when a forbidden state is reachable.
22. As a student, I want `PASS` when the search finishes and no reached state is bad, so that an unreachable bad state is not a violation.
23. As a student, I want the safe mutual-exclusion fixture, so that the reachable set is `(0, 0)`, `(1, 0)`, and `(0, 1)` and the verdict is `PASS`.
24. As a student, I want the unsafe fixture to add the buggy entry of `q` while `p` is critical, so that the reachable set is all four states and the verdict is `FAIL`.
25. As a student, I want the critical section of both processes to be unreachable in the safe fixture even though that state would stutter, so that the deadlock rule is not confused with a safety failure.
26. As a student, I want a false initial predicate to reach nothing and pass, so that vacuous safety is explicit.
27. As a student, I want the returned reachable set to contain every initial state and to be closed under the explicit successors, so that I can defend the fixed point without BDDs.
28. As a student, I want a configurable state limit whose default is 4096, so that a later benchmark cannot accidentally materialize a huge explicit set.
29. As a student, I want a search that finishes with exactly 4096 reachable states to return ordinary `PASS` or `FAIL`, so that meeting the limit is not treated as failure to finish.
30. As a student, I want `SKIPPED_LIMIT` when the search cannot be completed inside the limit, including when the initial states alone exceed it, so that an incomplete search is never reported as `PASS`.
31. As a student, I want the explicit checker to ignore OxiDD, so that agreement in a later milestone is evidence rather than a shared bug.
32. As a student, I want the same stutter, frame, and simultaneous-update rules available for the future symbolic transition relation, so that the two engines do not grow separate models.

## Implementation Decisions

- Expressions are an explicit tree: constant, variable, negation, conjunction, disjunction, and exclusive or. There is no formula parser and no use of Python `eval` or `exec`.
- A model holds a name, an ordered variable list, an initial predicate, a bad predicate, and guarded commands. A command holds a name, a guard, and a map from variable names to next-value expressions.
- Validation runs when the model is built. It rejects duplicate variable names, duplicate command names, references to unknown variables, and updates of unknown variables.
- A successor is computed by reading every right-hand side in the current tuple, then writing them together. Omitted variables are copied from the current tuple.
- If no guard is true, the only successor is the current tuple. An empty command list therefore yields only self-loops. This stutter is required by the project specification; the theory note that warns against silent self-loops does not apply.
- The explicit search state is a tuple of integers 0 and 1, one per variable, in the model's variable order. The two-character notation used for the mutex fixtures reads that tuple from the left.
- The search is breadth-first, with a queue and a visited set. It returns the full reachable set when it finishes. It does not ask a BDD which successors exist.
- The limit defaults to 4096 and can be changed per check. `SKIPPED_LIMIT` is returned only when completing the search would exceed the limit. A completed set of size 4096 still receives `PASS` or `FAIL`. If the initial valuations that satisfy the initial predicate already exceed the limit, the result is `SKIPPED_LIMIT`.
- `PASS` and `FAIL` are decided only after a completed search. `FAIL` means at least one reached tuple satisfies `bad`.
- The safe and unsafe mutual-exclusion models are the fixtures in the project specification, including the unreachable stuttering state where both processes are critical.
- OxiDD is not imported by the evaluator, the model, or the explicit search.

## Testing Decisions

- The seam is the explicit model API: build a guarded-command model, then observe validation errors, the reachable tuples, and the verdict. Expression meaning is checked by the states and successors that API produces, including a swap, an unchanged variable, two enabled commands, a deadlock stutter, and an empty command list.
- A good test states the expected tuples and verdict as literals taken from the specification. It does not recompute the expected set with the same search it is testing.
- Tests cover the safe fixture, the unsafe fixture, a false initial predicate, a completed search of a size that fits, a search that stops incomplete, and a limit equal to a completed reachable-set size of 4096 only if a fixture that reaches exactly that size is practical; otherwise a tiny model with the limit set equal to its reachable size stands in for that boundary, and a limit one smaller shows `SKIPPED_LIMIT`.
- The existing OxiDD smoke test remains the prior art for pytest. These new tests must pass without requiring a BDD result.
- The milestone is incomplete until those tests have been executed and their real result is reported.

## Out of Scope

- Compiling expressions or transition relations to OxiDD.
- Symbolic image, variable renaming, and the least-fixed-point BDD search.
- Comparing the explicit and symbolic engines.
- The parameterized toggle model, benchmark CSV files, plots, and the command-line interface.
- Counterexample traces, LTL, CTL, and backward preimage.
- Packing states into integers.

## Further Notes

- `SPEC.md` remains the implementation contract. This milestone is its explicit reference checker and the shared model that the symbolic checker must later consume.
- Grilling settled the tuple layout, the left-to-right reading of `00`, `10`, `01`, and `11`, the default limit of 4096, and the rule that `SKIPPED_LIMIT` means the search could not be completed.
- The test seam is that explicit model API. No second seam is added for OxiDD.
