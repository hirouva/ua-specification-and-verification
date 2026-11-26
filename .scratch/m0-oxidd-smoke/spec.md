Status: ready-for-agent

# Milestone 0: OxiDD environment and API smoke test

## Problem Statement

The course project needs a real symbolic safety checker on OxiDD, but the specification was written without a successful local run of the Python bindings. Inventing method names, or switching to another BDD library, would produce code the student cannot defend. Before any model checker exists, the installed `oxidd` package must show, in executable tests, how managers, constants, variables, Boolean operators, existential quantification, simultaneous substitution, equality, satisfiability, and node counting actually work.

## Solution

Stand up a minimal Python 3.11+ package at the repository root and pin `oxidd==0.13.0`. Run a smoke test that exercises those operations on two Boolean variables and records the verified signatures, the installed version, the platform, and any missing capability in API notes. If that exact version cannot be imported, keep the error text in the notes and stop. Do not implement the transition system, the explicit breadth-first search, or forward reachability in this milestone.

## User Stories

1. As a student, I want the package at the repository root next to the existing specification, so that there is one project rather than a nested copy of the specification.
2. As a student, I want Python 3.11 or newer in a local virtual environment, so that the coursework runtime matches the specification.
3. As a student, I want `oxidd` pinned to 0.13.0, so that a later reader can reproduce the API I verified.
4. As a student, I want pytest as the test runner, so that later milestones can add tests without changing the harness.
5. As a student, I want a smoke test I can run before any checker code exists, so that a wrong OxiDD assumption fails immediately.
6. As a student, I want the smoke test to create a BDD manager with an explicit node and cache budget, so that I can explain how the manager is constructed.
7. As a student, I want TRUE and FALSE constants from that manager, so that later fixed-point code can use the Boolean identities.
8. As a student, I want two named Boolean variables, so that conjunction, quantification, and renaming have a tiny witness.
9. As a student, I want `a AND b`, `NOT a`, and `a OR b` checked for equality and satisfiability, so that the Boolean algebra matches ordinary truth values.
10. As a student, I want existential quantification of `a` from `a AND b` to equal `b`, so that quantification is the cofactor disjunction from the textbook, not string deletion.
11. As a student, I want the quantification argument form recorded from the installed API, so that I do not assume a variable cube that this version does not accept.
12. As a student, I want substitution of `a_next` by `a` in `a_next AND b` to equal `a AND b`, so that the later simultaneous rename from next-state variables to current-state variables has a verified primitive.
13. As a student, I want function equality inside one manager, so that the reachable-set fixed point can stop on BDD equality.
14. As a student, I want satisfiability of a non-constant function to be true and of FALSE to be false, so that `G !Bad` can be decided by whether the violating set is satisfiable.
15. As a student, I want node counting either verified or explicitly marked unavailable, so that benchmark reports never invent a diagram size.
16. As a student, I want the verified method signatures, version, OS, and Python version written down, so that I can answer the professor without relying on illustrative snippets.
17. As a student, I want a failing install to be copied verbatim into the notes, so that the blocker is evidence rather than a guessed workaround.
18. As a student, I want the milestone to stop when 0.13.0 cannot be imported, so that I do not silently move to a newer OxiDD or to another library.
19. As a student, I want the real pytest output kept in the milestone report, so that success or failure is not a fabricated console log.
20. As a student, I want no transition-system AST, guarded commands, symbolic image, or explicit BFS in this change, so that the API check stays separable from the checker.
21. As a student, I want the forward-image design left untouched, so that the textbook's backward preimage CTL algorithms are not pulled into scope.
22. As a student, I want the stuttering self-loop rule left for a later milestone, so that this milestone does not reopen a semantics decision already fixed by the specification.

## Implementation Decisions

- The package lives at the repository root. The directory sketch in the specification describes modules, not a second project folder. The existing specification and theory notes stay where they are.
- Dependencies are declared for `oxidd==0.13.0` and pytest. No other BDD package is added.
- The single integration surface for this milestone is a smoke test that talks to OxiDD directly. A thin adapter may be sketched only if the smoke test needs shared helpers; the checker modules are not filled in.
- Manager creation, constants, variables, conjunction, disjunction, negation, existential quantification, substitution, equality, satisfiability, and node counting are called with the signatures the installed package actually exposes. Notes record those signatures.
- Quantification is checked on `a AND b` by removing `a` and comparing with `b`. The notes state whether the variable set is a cube, a list, or another form.
- Renaming is checked by substituting one next-state variable. Simultaneous multi-variable rename is required later for the image operation; this milestone only proves the primitive the installed API provides, and the notes say whether one call can rename many variables at once.
- If `oxidd==0.13.0` fails to install or import, the notes contain the command and the error output, and implementation stops. A newer release is out of scope until the student asks for it.
- Deadlock stuttering remains as specified for later milestones: when no guarded command is enabled, the transition relation is total via a self-loop. The theory note that warns against silent self-loops does not apply, because the specification requires this rule. It is not implemented now.
- Reachability stays forward least fixed point of the image. Backward preimage and general CTL are not implemented.

## Testing Decisions

- A good test asserts observable BDD results: equality to a known function, satisfiability, and unsatisfiability. It does not assert private Rust layout.
- The only test module in this milestone is the OxiDD smoke test. There is no prior test suite in the repository; this test is the pattern later milestones extend.
- The test must be executed. The milestone is incomplete if the only evidence is an unrun file.
- Node count is asserted only when the API documents a count. Otherwise the test records unavailability and does not fake a number.
- Install or import failure is a documented stop, not a skipped test that still reports success.

## Out of Scope

- Boolean expression AST, guarded-command models, mutex fixtures, and `toggle_n`.
- Explicit-state BFS and symbolic Post, including existential quantification of every current-state variable and simultaneous rename of the whole next-state vector inside the checker.
- Least-fixed-point reachability, `G !Bad` verdicts, CLI, benchmarks, plots, and notebooks.
- LTL, CTL, counterexample traces, variable reordering, and a homemade ROBDD engine.
- Any BDD backend other than OxiDD 0.13.0.
- Trying a different OxiDD version after 0.13.0 fails.

## Further Notes

- `SPEC.md` remains the implementation contract. `BDD_THEORY_NOTES.md` is the reading guide for characteristic functions, existential quantification as the disjunction of cofactors, and interleaved variable order. Where the textbook's symbolic CTL uses Pre, this project uses Post.
- Grilling settled three points: root layout, exact 0.13.0 with a hard stop, and Milestone 0 only until the smoke test has real output.
- The test seam is the OxiDD smoke test plus the API notes. No second seam is added for the checker.
