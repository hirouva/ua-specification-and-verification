"""Safety verification export: CSV, JSON counterexamples, and exit status."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from bdd_smc.cli import main
from bdd_smc.cross_check import CrossCheckError
from bdd_smc.explicit import Verdict
from bdd_smc.expressions import Const, evaluate
from bdd_smc.fixtures import mutex_safe, mutex_unsafe
from bdd_smc.model import Model
from bdd_smc.verification_export import BuiltModel, CatalogEntry, export_safety_results

ROOT = Path(__file__).resolve().parents[1]

_PASS = {
    "mutex-safe",
    "traffic-safe",
    "railroad-corrected",
    "traffic-history-safe",
    "auth-history-safe",
}
_FAIL = {
    "mutex-unsafe",
    "traffic-dark",
    "traffic-overlap",
    "railroad-textbook",
    "traffic-history-unsafe",
    "auth-history-unsafe",
}
_ORDER = (
    "mutex-safe",
    "mutex-unsafe",
    "traffic-safe",
    "traffic-dark",
    "traffic-overlap",
    "railroad-textbook",
    "railroad-corrected",
    "traffic-history-safe",
    "traffic-history-unsafe",
    "auth-history-safe",
    "auth-history-unsafe",
)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def test_happy_path_writes_agreed_csv_and_validated_symbolic_traces(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"

    markdown_path = tmp_path / "verification_results.md"
    status = export_safety_results(csv_path, json_path, markdown_path)

    assert status == 0
    rows = _rows(csv_path)
    assert [row["model"] for row in rows] == list(_ORDER)
    assert set(rows[0]) == {
        "model",
        "milestone",
        "safety_property",
        "explicit_verdict",
        "symbolic_verdict",
        "explicit_reachable_state_count",
        "symbolic_reachable_state_count",
        "cross_check_status",
        "counterexample_exists",
        "counterexample_length",
        "reason",
    }
    traces = json.loads(json_path.read_text())
    assert [item["model"] for item in traces] == [name for name in _ORDER if name in _FAIL]

    for row in rows:
        assert row["explicit_verdict"] == row["symbolic_verdict"]
        assert row["cross_check_status"] == "AGREE"
        assert row["reason"] == ""
        assert row["explicit_reachable_state_count"] == row["symbolic_reachable_state_count"]
        assert int(row["explicit_reachable_state_count"]) > 0
        if row["model"] in _PASS:
            assert row["explicit_verdict"] == "PASS"
            assert row["counterexample_exists"] == "no"
            assert row["counterexample_length"] == ""
        else:
            assert row["model"] in _FAIL
            assert row["explicit_verdict"] == "FAIL"
            assert row["counterexample_exists"] == "yes"
            assert row["counterexample_length"] != ""

    by_model = {item["model"]: item for item in traces}
    for row in rows:
        if row["model"] not in _FAIL:
            assert row["model"] not in by_model
            continue
        item = by_model[row["model"]]
        assert item["milestone"] == row["milestone"]
        assert item["length"] == int(row["counterexample_length"])
        assert item["length"] == len(item["trace"]) - 1
        _assert_trace_valid(row["model"], item["trace"])
        if row["milestone"] == "M8":
            assert "plant_trace" in item
            assert "monitor_trace" in item
            assert len(item["plant_trace"]) == len(item["trace"])
            assert len(item["monitor_trace"]) == len(item["trace"])
            assert item["monitor_trace"][-1] == "BAD"
            _assert_m8_projection(row["model"], item)
        else:
            assert "plant_trace" not in item
            assert "monitor_trace" not in item

    assert rows[0]["milestone"] == "M1-M3"
    assert rows[2]["milestone"] == "M7"
    assert rows[7]["milestone"] == "M8"
    assert "critical section" in rows[0]["safety_property"].lower()
    assert "lamp" in rows[2]["safety_property"].lower()
    assert "gate" in rows[5]["safety_property"].lower()
    assert "yellow" in rows[7]["safety_property"].lower()
    assert "pin" in rows[9]["safety_property"].lower()
    assert markdown_path.is_file()
    assert "# Safety verification results" in markdown_path.read_text()


def test_a_second_run_writes_the_same_files(tmp_path: Path) -> None:
    first_csv, first_json = tmp_path / "a.csv", tmp_path / "a.json"
    second_csv, second_json = tmp_path / "b.csv", tmp_path / "b.json"
    first_md, second_md = tmp_path / "a.md", tmp_path / "b.md"
    assert export_safety_results(first_csv, first_json, first_md) == 0
    assert export_safety_results(second_csv, second_json, second_md) == 0
    assert first_csv.read_text() == second_csv.read_text()
    assert first_json.read_text() == second_json.read_text()
    assert first_md.read_text() == second_md.read_text()


def test_checker_error_continues_and_records_the_reason(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    seen: list[str] = []

    def explicit_check(model: Model, **_kwargs: object) -> Verdict:
        seen.append(model.name)
        if model.name == "mutex-safe":
            raise RuntimeError("explicit exploded")
        return _pass_verdict()

    status = export_safety_results(
        csv_path,
        json_path,
        tmp_path / "verification_results.md",
        catalog=_two_mutex(),
        explicit_check=explicit_check,
        symbolic_check=_pass_symbolic,
        shortest_counterexample=_no_trace,
        cross_check=_agree,
    )

    assert status == 1
    assert seen == ["mutex-safe", "mutex-unsafe"]
    rows = _rows(csv_path)
    assert rows[0]["explicit_verdict"] == "ERROR"
    assert rows[0]["cross_check_status"] == "ERROR"
    assert "explicit exploded" in rows[0]["reason"]
    assert rows[0]["explicit_reachable_state_count"] == ""
    assert rows[0]["counterexample_length"] == ""
    assert rows[1]["explicit_verdict"] == "PASS"
    assert rows[1]["cross_check_status"] == "AGREE"
    assert rows[1]["reason"] == ""
    assert json.loads(json_path.read_text()) == []


def test_unexpected_cross_check_exception_is_recorded_and_later_models_continue(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    markdown_path = tmp_path / "verification_results.md"
    seen: list[str] = []

    def cross_check(model: Model, _explicit: Verdict, _symbolic: object, **_kwargs: object) -> object:
        seen.append(model.name)
        if model.name == "mutex-safe":
            raise RuntimeError("cross-check exploded")
        return object()

    status = export_safety_results(
        csv_path,
        json_path,
        markdown_path,
        catalog=_two_mutex(),
        explicit_check=lambda model, **_kwargs: _pass_verdict(),
        symbolic_check=_pass_symbolic,
        shortest_counterexample=_no_trace,
        cross_check=cross_check,
    )

    assert status == 1
    assert seen == ["mutex-safe", "mutex-unsafe"]
    rows = _rows(csv_path)
    assert rows[0]["model"] == "mutex-safe"
    assert rows[0]["cross_check_status"] == "ERROR"
    assert rows[0]["reason"] == "cross-check: RuntimeError: cross-check exploded"
    assert rows[1]["model"] == "mutex-unsafe"
    assert rows[1]["cross_check_status"] == "AGREE"
    assert rows[1]["reason"] == ""
    assert json.loads(json_path.read_text()) == []
    assert markdown_path.is_file()
    report = markdown_path.read_text()
    assert "mutex-safe" in report
    assert "ERROR" in report
    assert "cross-check: RuntimeError: cross-check exploded" in report


def test_disagreement_is_recorded_and_is_not_a_safety_fail(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"

    def symbolic_check(model: Model) -> object:
        if model.name == "mutex-unsafe":
            return _symbolic("FAIL", 4)
        return _symbolic("PASS", 3)

    def cross_check(_model: Model, explicit: Verdict, symbolic: object, **_kwargs: object) -> object:
        if explicit.result != symbolic.result:
            raise CrossCheckError(
                f"verdict mismatch: explicit {explicit.result}, symbolic {symbolic.result}"
            )
        return object()

    status = export_safety_results(
        csv_path,
        json_path,
        tmp_path / "verification_results.md",
        catalog=_two_mutex(),
        explicit_check=lambda model, **_kwargs: _pass_verdict(),
        symbolic_check=symbolic_check,
        shortest_counterexample=lambda model: ((0, 0), (1, 0), (1, 1)),
        cross_check=cross_check,
    )

    assert status == 1
    rows = _rows(csv_path)
    assert rows[0]["model"] == "mutex-safe"
    assert rows[0]["cross_check_status"] == "AGREE"
    assert rows[0]["counterexample_exists"] == "no"
    assert rows[1]["explicit_verdict"] == "PASS"
    assert rows[1]["symbolic_verdict"] == "FAIL"
    assert rows[1]["cross_check_status"] == "DISAGREE"
    assert "verdict mismatch" in rows[1]["reason"]
    documents = json.loads(json_path.read_text())
    assert [item["model"] for item in documents] == ["mutex-unsafe"]
    assert documents[0]["length"] == 2


def test_invalid_symbolic_trace_is_an_error_and_is_omitted(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"

    status = export_safety_results(
        csv_path,
        json_path,
        tmp_path / "verification_results.md",
        catalog=( _mutex_entry("mutex-unsafe", mutex_unsafe),),
        explicit_check=lambda model, **_kwargs: _fail_verdict(),
        symbolic_check=lambda model: _symbolic("FAIL", 1),
        shortest_counterexample=lambda model: ((1, 1),),
        cross_check=_agree,
    )

    assert status == 1
    row = _rows(csv_path)[0]
    assert row["symbolic_verdict"] == "FAIL"
    assert row["cross_check_status"] == "ERROR"
    assert row["counterexample_exists"] == "no"
    assert row["counterexample_length"] == ""
    assert "initial" in row["reason"]
    assert json.loads(json_path.read_text()) == []


def test_one_state_trace_has_length_zero(tmp_path: Path) -> None:
    already_bad = Model(
        name="already-bad",
        variables=("p",),
        initial=Const(True),
        bad=Const(True),
        commands=(),
    )
    entry = CatalogEntry(
        "already-bad",
        "M7",
        "The state is already bad.",
        lambda: BuiltModel(already_bad),
    )
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"

    status = export_safety_results(
        csv_path,
        json_path,
        tmp_path / "verification_results.md",
        catalog=(entry,),
        explicit_check=lambda model, **_kwargs: Verdict(
            reachable=frozenset({(0,)}),
            result="FAIL",
            runtime_seconds=0.0,
        ),
        symbolic_check=lambda model: _symbolic("FAIL", 1),
        shortest_counterexample=lambda model: ((0,),),
        cross_check=_agree,
    )

    assert status == 0
    row = _rows(csv_path)[0]
    assert row["counterexample_length"] == "0"
    document = json.loads(json_path.read_text())[0]
    assert document["length"] == 0
    assert len(document["trace"]) - 1 == 0


def test_export_command_returns_the_export_status(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        "bdd_smc.cli.export_safety_results",
        lambda *_args, **_kwargs: 1,
    )
    status = main(
        [
            "export-safety",
            "--csv",
            str(tmp_path / "safety.csv"),
            "--json",
            str(tmp_path / "counterexamples.json"),
        ]
    )
    assert status == 1


_REPORT_HEADINGS = (
    "## Summary of verified safety properties",
    "## Results",
    "## Comparison of explicit BFS and symbolic BDD",
    "## Selected counterexamples",
    "## Milestone 7",
    "## Milestone 8",
    "## Limitations",
)


def test_report_headings_and_table_cells_match_the_csv_row(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    markdown_path = tmp_path / "verification_results.md"

    status = export_safety_results(csv_path, json_path, markdown_path)

    assert status == 0
    report = markdown_path.read_text()
    for heading in _REPORT_HEADINGS:
        assert heading in report
    assert "state invariant" in report
    assert "bad condition on the current state" in report
    assert "history-dependent regular safety" in report
    assert "finite-state monitor" in report
    assert "modeled transition systems" in report
    assert "real-world implementation" in report
    assert "not fully successful" not in report
    row = next(item for item in _rows(csv_path) if item["model"] == "mutex-unsafe")
    table_row = next(
        line for line in report.splitlines() if line.startswith("| mutex-unsafe |")
    )
    for column in (
        "milestone",
        "safety_property",
        "explicit_verdict",
        "symbolic_verdict",
        "explicit_reachable_state_count",
        "symbolic_reachable_state_count",
        "cross_check_status",
        "counterexample_exists",
        "counterexample_length",
    ):
        assert row[column] in table_row
    documents = json.loads(json_path.read_text())
    for name in (
        "mutex-unsafe",
        "railroad-textbook",
        "traffic-history-unsafe",
        "auth-history-unsafe",
    ):
        assert f"### {name}" in report
        document = next(item for item in documents if item["model"] == name)
        assert str(document["trace"][0]) in report or _assignment_text(document["trace"][0]) in report


def test_unsuccessful_report_states_the_reasons(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    markdown_path = tmp_path / "verification_results.md"

    def explicit_check(model: Model, **_kwargs: object) -> Verdict:
        raise RuntimeError("explicit exploded")

    status = export_safety_results(
        csv_path,
        json_path,
        catalog=(_mutex_entry("mutex-unsafe", mutex_unsafe),),
        explicit_check=explicit_check,
        symbolic_check=_pass_symbolic,
        shortest_counterexample=_no_trace,
        cross_check=_agree,
        markdown_path=markdown_path,
    )

    assert status == 1
    report = markdown_path.read_text()
    assert "The verification run was not fully successful." in report
    assert "explicit exploded" in report
    assert "ERROR" in report
    assert "did not agree" not in report
    assert "disagreed" not in report.lower()
    note = report.index("The verification run was not fully successful.")
    claim = report.find("The traces below are the validated shortest symbolic counterexamples")
    assert claim == -1 or note < claim
    assert "because the run failed" in report
    assert report.index("not fully successful") < report.index("because the run failed")


def test_disagreement_report_uses_disagreement_wording(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    markdown_path = tmp_path / "verification_results.md"

    def cross_check(_model: Model, explicit: Verdict, symbolic: object, **_kwargs: object) -> object:
        if explicit.result != symbolic.result:
            raise CrossCheckError("verdict mismatch: explicit PASS, symbolic FAIL")
        return object()

    status = export_safety_results(
        csv_path,
        json_path,
        catalog=(_mutex_entry("mutex-unsafe", mutex_unsafe),),
        explicit_check=lambda model, **_kwargs: _pass_verdict(),
        symbolic_check=lambda model: _symbolic("FAIL", 4),
        shortest_counterexample=lambda model: ((0, 0), (1, 0), (1, 1)),
        cross_check=cross_check,
        markdown_path=markdown_path,
    )

    assert status == 1
    report = markdown_path.read_text()
    assert "The verification run was not fully successful." in report
    assert "verdict mismatch" in report
    assert "disagreed" in report.lower()
    note = report.index("The verification run was not fully successful.")
    selected = report.index("## Selected counterexamples")
    assert note < selected


def test_cli_always_writes_the_markdown_report(tmp_path: Path, monkeypatch) -> None:
    captured: dict[str, Path] = {}

    def record(csv_path: Path, json_path: Path, markdown_path: Path, **_kwargs: object) -> int:
        captured["markdown_path"] = Path(markdown_path)
        return 0

    monkeypatch.setattr("bdd_smc.cli.export_safety_results", record)
    status = main(
        [
            "export-safety",
            "--csv",
            str(tmp_path / "safety.csv"),
            "--json",
            str(tmp_path / "counterexamples.json"),
        ]
    )

    assert status == 0
    assert captured["markdown_path"] == Path("docs/verification_results.md")


def test_m8_catalog_uses_the_named_product_factories() -> None:
    from bdd_smc.fixtures import (
        auth_history_safe_product,
        auth_history_unsafe_product,
        traffic_history_safe_product,
        traffic_history_unsafe_product,
    )
    from bdd_smc.verification_export import default_catalog

    factories = {
        "traffic-history-safe": traffic_history_safe_product,
        "traffic-history-unsafe": traffic_history_unsafe_product,
        "auth-history-safe": auth_history_safe_product,
        "auth-history-unsafe": auth_history_unsafe_product,
    }
    matched = [entry for entry in default_catalog() if entry.name in factories]
    assert [entry.name for entry in matched] == list(factories)
    for entry in matched:
        built = entry.build()
        assert built.product is not None
        assert built.model == factories[entry.name]()
        assert built.product.model == built.model


def test_mismatched_named_product_is_an_error(tmp_path: Path) -> None:
    from bdd_smc.monitor_fixtures import red_preceded_by_yellow, traffic_history_safe
    from bdd_smc.monitor_product import build_monitored_product

    product = build_monitored_product(traffic_history_safe(), red_preceded_by_yellow())
    entry = CatalogEntry(
        "traffic-history-safe",
        "M8",
        "Red is immediately preceded by yellow.",
        lambda: BuiltModel(mutex_safe(), product),
    )
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    markdown_path = tmp_path / "verification_results.md"

    status = export_safety_results(
        csv_path,
        json_path,
        catalog=(entry,),
        explicit_check=lambda model, **_kwargs: _pass_verdict(),
        symbolic_check=_pass_symbolic,
        shortest_counterexample=_no_trace,
        cross_check=_agree,
        markdown_path=markdown_path,
    )

    assert status == 1
    row = _rows(csv_path)[0]
    assert row["explicit_verdict"] == "ERROR"
    assert row["symbolic_verdict"] == "ERROR"
    assert row["cross_check_status"] == "ERROR"
    assert "named product" in row["reason"]
    report = markdown_path.read_text()
    assert "disagreed" not in report.lower()
    assert "did not agree" not in report


def _assignment_text(state: dict[str, int]) -> str:
    return ", ".join(f"{name}={bit}" for name, bit in state.items())


def test_generated_markdown_is_what_callers_read(tmp_path: Path) -> None:
    csv_path = tmp_path / "safety.csv"
    json_path = tmp_path / "counterexamples.json"
    markdown_path = tmp_path / "report.md"

    status = export_safety_results(
        csv_path,
        json_path,
        catalog=(_mutex_entry("mutex-safe", mutex_safe),),
        explicit_check=lambda model, **_kwargs: _pass_verdict(),
        symbolic_check=_pass_symbolic,
        shortest_counterexample=_no_trace,
        cross_check=_agree,
        markdown_path=markdown_path,
    )

    assert status == 0
    report = markdown_path.read_text()
    assert "mutex-safe" in report
    assert "AGREE" in report
    assert "Every exported row finished with an agreeing verdict." in report


def _two_mutex() -> tuple[CatalogEntry, ...]:
    return (
        _mutex_entry("mutex-safe", mutex_safe),
        _mutex_entry("mutex-unsafe", mutex_unsafe),
    )


def _mutex_entry(name: str, factory) -> CatalogEntry:
    def build() -> BuiltModel:
        model = factory()
        return BuiltModel(Model(name, model.variables, model.initial, model.bad, model.commands))

    return CatalogEntry(name, "M1-M3", "Mutual exclusion.", build)


def _pass_verdict() -> Verdict:
    return Verdict(reachable=frozenset({(0, 0)}), result="PASS", runtime_seconds=0.0)


def _fail_verdict() -> Verdict:
    return Verdict(reachable=frozenset({(0, 0), (1, 1)}), result="FAIL", runtime_seconds=0.0)


def _pass_symbolic(_model: Model) -> object:
    return _symbolic("PASS", 1)


def _symbolic(result: str, count: int) -> object:
    class _Result:
        pass

    value = _Result()
    value.result = result
    value.reachable_state_count = count
    return value


def _no_trace(_model: Model) -> None:
    return None


def _agree(*_args: object, **_kwargs: object) -> object:
    return object()


def _assert_m8_projection(name: str, item: dict) -> None:
    from bdd_smc.verification_export import default_catalog

    built = next(entry for entry in default_catalog() if entry.name == name).build()
    product = built.product
    assert product is not None
    codes = {code: monitor for monitor, code in product.monitor_state_codes.items()}
    for state, plant, monitor in zip(item["trace"], item["plant_trace"], item["monitor_trace"], strict=True):
        assert plant == {variable: state[variable] for variable in product.plant_variables}
        bits = tuple(state[variable] for variable in product.monitor_variables)
        assert monitor == codes[bits]


def _assert_trace_valid(name: str, trace: list[dict[str, int]]) -> None:
    from bdd_smc.verification_export import default_catalog

    entry = next(item for item in default_catalog() if item.name == name)
    built = entry.build()
    model = built.model
    states = [tuple(assignment[variable] for variable in model.variables) for assignment in trace]
    assert states
    assert evaluate(model.initial, dict(zip(model.variables, states[0], strict=True))) == 1
    for previous, nxt in zip(states, states[1:], strict=False):
        assert nxt in model.successors(previous)
    assert evaluate(model.bad, dict(zip(model.variables, states[-1], strict=True))) == 1
    if built.product is not None:
        codes = {code: monitor for monitor, code in built.product.monitor_state_codes.items()}
        for assignment in trace:
            plant = {name: assignment[name] for name in built.product.plant_variables}
            bits = tuple(assignment[name] for name in built.product.monitor_variables)
            assert set(plant) == set(built.product.plant_variables)
            assert bits in codes
