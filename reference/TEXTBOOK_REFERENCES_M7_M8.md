# Textbook Reference Map for M7 and M8

**Project:** BDD-Based Symbolic Model Checking for Safety Properties  
**Reference:** Christel Baier and Joost-Pieter Katoen, *Principles of Model Checking*, MIT Press, 2008.  
**Status:** Source-checked notes for the coding agent; **not** an implementation specification.  
**Repository destination:** `reference/TEXTBOOK_REFERENCES_M7_M8.md`.  
**Related files:** [`../SPEC.md`](../SPEC.md), [`BDD_THEORY_NOTES.md`](BDD_THEORY_NOTES.md). The milestone specifications are [`../M7_SPEC.md`](../M7_SPEC.md) and [`../M8_SPEC.md`](../M8_SPEC.md). Historical issues: [Milestone 7](https://github.com/hirouva/ua-specification-and-verification/issues/69) and [Milestone 8](https://github.com/hirouva/ua-specification-and-verification/issues/70).

## How to use this file

- Consult the **printed textbook page number**, not only the PDF viewer's page index. In the PDF checked for this document, **PDF page = printed page + 19** for the sections below.
- Keep **source facts** distinct from **project-specific choices**. The textbook gives transition-system examples, properties, and verification theorems. Our repository's Python model encodings, modified safe variants, monitor representation, and OxiDD integration are engineering decisions.
- Do **not** copy textbook figures or lengthy text into the public repository. Recreate original tables/diagrams with attribution if necessary.
- Do not describe the combined M8 monitor-plus-BDD implementation as an algorithm printed verbatim in the textbook; it combines concepts from **Chapter 4** and **Section 6.7**.

## 1. Direct references and what they actually establish

| Printed page(s) | Exact location | Source-supported content | Planned use |
|---|---|---|---|
| 51-54 | **Example 2.30**, Railroad Crossing; **Figures 2.15-2.16** (pp. 53-54) | Parallel Train, Controller, and Gate transition systems; unsafe execution while gate is up | M7 railroad model and counterexample |
| 107-110 | **Section 3.3.1**, Invariants; **Algorithms 3-4** (pp. 109-110) | A state invariant is checked over reachable states; finite bad-state paths are counterexamples | M7 checker interpretation |
| 111-112 | **Section 3.3.2**, Safety Properties; **Definition 3.22** (p. 112) | Some safety properties depend on finite execution history rather than only the current state; bad prefixes | M8 motivation |
| 112-113 | **Example 3.23**, A Safety Property for a Traffic Light; **Figure 3.9** (p. 113) | (a) at least one lamp lit, (b) never two lit, (c) red immediately preceded by yellow; (c) is safety but not a state invariant | M7 traffic invariant; M8 history example |
| 113-114 | **Example 3.24**, Beverage Vending Machine | Accumulated coins must never be fewer than dispensed drinks | Limitations discussion, NOT an unbounded-state implementation |
| 159-161 | **Section 4.2.1**, Regular Safety Properties; **Lemma 4.12** (p. 161) | Regularity of a safety property can be characterized using regular minimal bad-prefix languages | M8 theoretical scope |
| 162-163 | **Example 4.14**, Traffic Light; **Figure 4.5** (p. 162) | An NFA for bad prefixes of the immediately-preceded-by-yellow requirement | M8 monitor reference |
| 163 | **Example 4.15**, A Nonregular Safety Property | The unbounded coin/drink counting requirement is a safety property whose minimal bad-prefix language is nonregular | M8 limitation; distinguish regular safety from general safety |
| 163-165 | **Section 4.2.2** and **Definition 4.16** (p. 165) | Product of a transition system and an NFA recognizing bad prefixes; crucial initial-observation and transition-observation rules | M8 product synchronization semantics |
| 165-166 | **Example 4.18**, A Product Automaton; **Figure 4.6** (p. 166) | German traffic light, bad-prefix automaton, and reachable product; includes a red+yellow physical phase | M8 cross-check against a worked product example |
| 167-168 | **Theorem 4.19** (p. 167) and **Corollary 4.20** (p. 168) | Regular safety satisfaction is equivalent to an invariant excluding accepting monitor states in the product | M8 soundness argument and trace interpretation |
| 168-169 | **Example 4.21** (pp. 168-169) and **Algorithm 5** (p. 169) | Check the product invariant and project product counterexamples onto original TS states; initially red traffic light violates the property | M8 test cases and result projection |
| 381-386 | **Section 6.7.1**, Switching Functions | Boolean predicates, existential quantification and renaming | Existing OxiDD backend; M7 and M8 |
| 386-391 | **Section 6.7.2**, Encoding Transition Systems by Switching Functions | Characteristic functions for state sets and transition relation; symbolic *backward* preimage/fixed point | Existing backend and product model encoding |
| 392-421 | **Sections 6.7.3-6.7.4** | OBDDs/ROBDDs, reduction, variable-order dependence, algorithms | Why the project's symbolic representation works |

### Page-index example

Printed p. 165 (Definition 4.16) is PDF page 184 in the checked edition. Printed p. 390 (symbolic predecessor computation) is PDF page 409.

## 2. M7 traffic light: important source distinction

**Direct source, Example 3.23, printed pp. 112-113:** The traffic-light propositions are `red`, `yellow`, and `green`. Two **separate invariants** are discussed:

```text
AtLeastOne = red OR yellow OR green
AtMostOne  = NOT(red AND yellow)
            AND NOT(red AND green)
            AND NOT(yellow AND green)
ExactlyOne = AtLeastOne AND AtMostOne
Bad        = NOT ExactlyOne
```

`ExactlyOne` is the **project's conjunction** of the textbook's two independently described requirements; the source does not present that conjunction as an automatically generated checker. M7 should test *both* failure modes: all lights off and multiple lights lit.

**Important:** The **German traffic-light system in Example 4.18, printed pp. 165-166, is not identical to this three-exclusive-phase model.** It has a physical `red+yellow` phase. Do not impose the M7 `ExactlyOne` property on that worked example or treat the two models as interchangeable. The book's explicit labeling in Figure 4.6 is also part of that example and must not be silently replaced by a physically inferred labeling.

**Project choice, not textbook fact:** M7 will implement an original three-Boolean-lamp system with well-defined safe/faulty guarded commands. These will be **case studies based on Example 3.23**, not claimed to reproduce a particular transition graph drawn there.

## 3. M7 railroad crossing: exact essential counterexample

**Direct source, Example 2.30, printed pp. 51-54:** The system is `Train || Gate || Controller`. The diagram gives Train locations `far`, `near`, `in`; Gate locations `up`, `down`; Controller locations `0`, `1`, `2`, `3`.

A specifically discussed unsafe execution fragment is:

```text
<far, 0, up> --approach--> <near, 1, up>
              --enter--> <in, 1, up>   [unsafe]
```

The target invariant is that a train **at the crossing** must never coexist with an **open gate**:

```text
Bad = (train_location == in) AND (gate_location == up)
```

**Important modeling obligation:** Figures 2.15 and 2.16 include handshaking and interleaving. The existing repository's guarded commands do not natively carry the textbook's action-synchronization operators. An M7 reconstruction must either derive the reachable *global transition relation* from Figure 2.16 or document a precisely delimited abstraction. Preserve the source's unsafe prefix and do not invent an unverifiable full reconstruction.

**Project choice:** A corrected/safe variant (e.g. restricting entrance until the gate is down) is **our modification**, not a claim that the textbook's original example is safe. Check all reachable states after the modification rather than assuming it works.

**Timing limit:** The textbook notes that the abstraction is time-abstract; checking quantitative gate-lowering time would require a different model (later chapters on real time). This is outside M7.

## 4. M8: regular safety as an invariant on a product

**Direct source, Definition 4.16, printed p. 165:** Given a transition system `TS` with state labeling `L(s)` and an NFA `A` for bad prefixes, the product has states `(s,q)`.

The initial product states must account for the **initial system observation**:

```text
I_product = { (s0, q) : s0 in I_TS and
              some q0 in I_A has q in delta(q0, L(s0)) }
```

For a transition `s -> t`, the monitor/automaton consumes the **target** observation `L(t)`:

```text
(s, q) -> (t, p)   iff   s -> t in TS and p in delta(q, L(t))
```

The use of `L(s0)` **during initialization**, then `L(t)` **on each transition**, is crucial: it prevents missing a violation in the initial state and prevents reading one observation twice.

**Direct source, Theorem 4.19 and Algorithm 5, pp. 167-169:** A regular safety property holds iff the product satisfies the invariant that an accepting bad-prefix-automaton state is never reached. A product counterexample projects to a finite bad prefix of the original transition system.

**Project-specific engineering extension:** M8 will implement a reusable **total deterministic finite monitor** with Boolean-observation predicates and a permanently bad sink. It will compile a monitored product to the repository's existing Boolean `Model`, then reuse OxiDD symbolic reachability. The book uses an **NFA** in its general theory; deterministic monitors are an intentional M8 implementation restriction, not a claim that the book only supports deterministic automata.

## 5. M8 traffic-light temporal rule

**Direct source, Example 3.23 (pp. 112-113), Example 4.14 (p. 162), Example 4.21 (pp. 168-169):** A red phase must be **immediately preceded** by a yellow phase. A red **initial** phase violates the requirement, since no prior phase exists.

For observation positions numbered starting at zero:

```text
For every i >= 0:
    if red(i) then i > 0 AND yellow(i-1)
```

**Project-specific monitor design:** Keep the finite status of whether the **previous observation** was yellow and a sticky violation status. The monitor consumes the initial observation before the first transition. A safe `green -> yellow -> red` cycle and an unsafe `green -> red` shortcut are suitable contrasting *new* models; do not describe these as an exact reproduction of Figure 4.6.

**Second monitor, project extension motivated by Chapter 3:** Use an independent, simple finite-memory rule such as **no withdrawal before an earlier successful PIN event**. This is motivated by the ATM discussion in §3.3.2 (printed pp. 111-112). It is **not** the same property as the book's unbounded coin-balance example.

## 6. Limits: nonregular safety and finite Boolean state encodings

**Direct source, Example 4.15, printed p. 163:** The unbounded coin/drink balance requirement is a safety property, but its minimal bad-prefix language is **nonregular**. The book gives a context-free but nonregular counting-language witness, written schematically as:

```text
{ pay^n drink^(n+1) : n >= 0 }
```

Here `n` is a nonnegative integer; `pay` is a coin event and `drink` is a dispensed-drink event. The book does **not** present this as a theorem that all BDD techniques fail on all infinite-state systems.

**Direct source, Section 6.7 introduction, printed pp. 381-382:** The discussed BDD model-checking encoding starts with a **finite** transition system and a **fixed number** of Boolean variables.

**Deduction specific to this project:** A fixed finite monitor/product BDD cannot distinguish an unbounded exact integer balance. A *bounded* balance monitor can be built, but proving that bounded model safe does **not** prove the original unbounded property. Do not claim that BDDs in general categorically cannot be used in analyses of infinite-state systems.

## 7. Reading order for the implementation

**M7:** Example 3.23 (pp. 112-113) -> Example 2.30 and Figures 2.15-2.16 (pp. 51-54) -> invariant checking §3.3.1 (pp. 107-110) -> existing `reference/BDD_THEORY_NOTES.md` / §6.7.

**M8:** Definition 3.22 (p. 112) -> Example 4.14 (p. 162) -> Definition 4.16 (p. 165) -> Theorem 4.19 (p. 167) -> Example 4.21 and Algorithm 5 (pp. 168-169) -> §6.7 (pp. 381-421).

## 8. Source vs. implementation claims checklist

- [ ] The user-facing README cites the **exact printed pages** above.
- [ ] `traffic-safe`, `traffic-dark`, and `traffic-overlap` (if created) are called **project models based on Example 3.23**, not a reproduction of Figure 4.6.
- [ ] The railroad model contains the textbook's *actual unsafe prefix* and documents any abstraction of Figure 2.16.
- [ ] M8 distinguishes textbook NFA-product theory from our deterministic finite-monitor implementation.
- [ ] Initialization consumes the first observation exactly once.
- [ ] Product transitions consume the **target** observation.
- [ ] Product counterexamples are projected to the original system without treating monitor bits as environmental signals.
- [ ] Unbounded coin-balance counting is presented as a **limitation**, not an unimplemented promise.
- [ ] Neither the textbook PDF nor copyrighted figures are committed to the public repo.

**Bibliographic reference:** Baier, C. and Katoen, J.-P. (2008). *Principles of Model Checking*. MIT Press.
