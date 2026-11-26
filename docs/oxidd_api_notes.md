# OxiDD API notes

Installed `oxidd` 0.13.0. Import succeeded:

```text
.venv/bin/python -c "import oxidd; import importlib.metadata as m; print(m.version('oxidd'))"
```

Result: `0.13.0` (Python 3.11, macOS arm64 wheel `oxidd-0.13.0-cp39-abi3-macosx_11_0_arm64`).

Smoke test rechecked the same pin on Python 3.11.7 (`3.11.7 (main, Dec 15 2023, 12:09:56) [Clang 14.0.6 ]`), platform `macOS-26.6.2-arm64-arm-64bit`. Command and stdout:

```text
.venv/bin/python -m pytest -v tests/test_oxidd_smoke.py
============================= test session starts ==============================
platform darwin -- Python 3.11.7, pytest-9.2.0, pluggy-1.7.0 -- /Users/hirotoshiubata/workspace/ua-specification-and-verification/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/hirotoshiubata/workspace/ua-specification-and-verification
configfile: pyproject.toml
collecting ... collected 5 items

tests/test_oxidd_smoke.py::test_constants_and_operators_match_known_boolean_results PASSED [ 20%]
tests/test_oxidd_smoke.py::test_existential_quantification_of_a_from_a_and_b_equals_b PASSED [ 40%]
tests/test_oxidd_smoke.py::test_substitution_replaces_a_next_with_a PASSED [ 60%]
tests/test_oxidd_smoke.py::test_one_substitution_can_rename_many_variables PASSED [ 80%]
tests/test_oxidd_smoke.py::test_node_count_is_available_for_a_single_variable PASSED [100%]

============================== 5 passed in 0.02s ===============================
```

Verified signatures from `help` / docstrings on `oxidd.bdd` 0.13.0 (not assumed from the project spec):

| Operation | Signature |
| --- | --- |
| Manager | `BDDManager(inner_node_capacity, apply_cache_capacity, threads)` |
| Named variables | `BDDManager.add_named_vars(names: Iterable[str]) -> range` |
| TRUE / FALSE | `BDDManager.true() -> BDDFunction`, `BDDManager.false() -> BDDFunction` |
| Variable | `BDDManager.var(var: int \| str) -> BDDFunction` |
| Name lookup | `BDDManager.name_to_var(name: str) -> int \| None` |
| AND / OR / NOT | `BDDFunction.__and__`, `__or__`, `__invert__` (operators `&`, `\|`, `~`) |
| Equality | `BDDFunction.__eq__` (`==`). Ordering comparisons are not logical implication. |
| Satisfiability | `BDDFunction.satisfiable() -> bool` |
| Existential quantification | `BDDFunction.exists(vars: BDDFunction) -> BDDFunction` |
| Substitution object | `BDDFunction.make_substitution(pairs: Iterable[tuple[int, BDDFunction]]) -> BDDSubstitution` |
| Apply substitution | `BDDFunction.substitute(substitution: BDDSubstitution) -> BDDFunction` |
| Node count | `BDDFunction.node_count() -> int` |

Existential quantification takes a **cube**: one `BDDFunction` that is the conjunction of the variables to remove. It does not take a Python list or a set of names. The docstring says the argument is “a set of variables represented as conjunction thereof.” A local call confirmed a multi-variable cube: `(a & a_next & b).exists(a & a_next)` equals `b`. The smoke test checks the one-variable case required by the milestone: quantifying `a` out of `a AND b` equals `b`.

`make_substitution` accepts many `(variable_number, replacement)` pairs in one call. `substitute` applies that mapping in parallel, so one call can rename several variables at once. Example checked in the smoke test: replacing `a_next` with `a` and `b` with FALSE in `a_next AND b` yields FALSE.

Node count is available. `node_count` returns the number of descendant nodes, including the node referenced by the function and the terminal nodes. A single Boolean variable has node count 3. The manager also exposes `num_inner_nodes()`, which counts inner nodes in the whole manager; the smoke test asserts the per-function count.
